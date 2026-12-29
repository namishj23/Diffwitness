"""Build one project at two commits with the same Python and packages, and run a test on both.

Package versions are resolved once, from the before version's own requirements, using only
releases published by a cutoff date (the PR's merge date). Both versions run on that one
environment image. Each version's own requirements are resolved as well, so a PR that changes
its dependencies is recorded rather than hidden (Roadmap v2 p.4, sessions 3 and 4).
"""

from __future__ import annotations

import hashlib
import re
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Mapping, Sequence, Tuple

from sandbox.build import build_image
from sandbox.client import SandboxError
from sandbox.results import (
    AFTER, BEFORE, RUNS_PER_VERSION, PairedRecord, TestRun, VersionRecord, read_run,
)
from sandbox.runner import SANDBOX_USER, WORK_DIRECTORY, Limits, Outcome, run_in_sandbox

UV_IMAGE = ("ghcr.io/astral-sh/uv:0.14.0"
            "@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f")
HARNESS = Path(__file__).resolve().parent / "inside" / "run_one_test.py"
SOURCE = "/src"
_SAFE = re.compile(r"^[A-Za-z0-9._/:@=+\[\]-]+$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_CUTOFF = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


@dataclass(frozen=True)
class Recipe:
    """How to build one project. Written by hand and reviewed; never taken from a PR."""

    repository: str  # https://github.com/owner/name
    python_image: str  # pinned by digest
    requirements: Sequence[str]  # arguments to `uv pip compile`, relative to the source
    environment: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not re.match(r"^https://github\.com/[\w.-]+/[\w.-]+$", self.repository):
            raise SandboxError(f"not a GitHub repository: {self.repository!r}")
        if "@sha256:" not in self.python_image:
            raise SandboxError("the Python image must be pinned by digest")
        values = [self.python_image, *self.requirements]
        values += [text for pair in self.environment.items() for text in pair]
        for value in values:
            if _SAFE.match(value) is None:
                raise SandboxError(f"unsafe value in recipe: {value!r}")


def _fetch(repository: str, commit: str) -> str:
    return (f"RUN git init -q {SOURCE} && cd {SOURCE} && git fetch -q --depth 1 {repository} "
            f"{commit} && git checkout -q FETCH_HEAD && test \"$(git rev-parse HEAD)\" = {commit}\n")


def environment_dockerfile(recipe: Recipe, before: str, cutoff: str) -> str:
    """Python plus the packages the before version needed on the cutoff date. No project code."""
    if not _COMMIT.match(before) or not _CUTOFF.match(cutoff):
        raise SandboxError(f"bad commit or cutoff: {before!r}, {cutoff!r}")
    variables = "".join(f"ENV {k}={v}\n" for k, v in sorted(recipe.environment.items()))
    return (
        f"FROM {UV_IMAGE} AS uv\n"
        f"FROM {recipe.python_image} AS base\n"
        "COPY --from=uv /uv /usr/local/bin/uv\n"
        f"ENV UV_SYSTEM_PYTHON=1 UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never UV_EXCLUDE_NEWER={cutoff}\n"
        f"{variables}"
        "FROM base AS resolve\n"
        f"{_fetch(recipe.repository, before)}"
        f"RUN cd {SOURCE} && uv pip compile -q --no-header --no-annotate "
        f"{' '.join(recipe.requirements)} -o /environment.lock\n"
        "FROM base\n"
        "COPY --from=resolve /environment.lock /environment.lock\n"
        "RUN uv pip install -q -r /environment.lock && uv pip freeze -q > /installed.txt\n"
        # Some projects look up the current user's name, so the sandbox user needs one.
        f"RUN useradd --uid {SANDBOX_USER.split(':')[0]} --no-create-home --home-dir /tmp "
        "--shell /usr/sbin/nologin sandbox\n"
    )


def version_dockerfile(recipe: Recipe, environment_image: str, commit: str) -> str:
    """The shared environment plus the project's source at one commit."""
    if not _COMMIT.match(commit):
        raise SandboxError(f"bad commit: {commit!r}")
    return (
        f"FROM {environment_image}\n"
        f"{_fetch(recipe.repository, commit)}"
        f"RUN cd {SOURCE} && uv pip compile -q --no-header --no-annotate "
        f"{' '.join(recipe.requirements)} -o /declared.lock\n"
    )


def _timed_build(dockerfile: str, tag: str) -> Tuple[str, float]:
    started = time.monotonic()
    image = build_image({"Dockerfile": dockerfile.encode()}, tag, no_cache=True)
    return image, round(time.monotonic() - started, 1)


def _read(image: str, *command: str) -> str:
    result = run_in_sandbox(image, list(command))
    if result.outcome is not Outcome.EXITED or result.exit_code != 0:
        raise SandboxError(f"could not run {command} in {image}: {result.stderr[-500:]!r}")
    return result.stdout.decode("utf-8")


def _packages(image: str, path: str) -> List[str]:
    return sorted(x for x in _read(image, "cat", path).splitlines() if x and x[0] not in "#-")


def repeat_test(image: str, test_id: str, limits: Limits) -> List[TestRun]:
    """Run one test RUNS_PER_VERSION times, each in a new container, in order."""
    harness = {HARNESS.name: HARNESS.read_bytes()}
    runs = []
    for number in range(1, RUNS_PER_VERSION + 1):
        token = secrets.token_hex(16)
        command = ["python", f"{WORK_DIRECTORY}/{HARNESS.name}", token, SOURCE, test_id]
        runs.append(read_run(number, run_in_sandbox(image, command, harness, limits), token))
    return runs


def run_pair(
    recipe: Recipe, pr: str, before: str, after: str, cutoff: str, test_id: str, limits: Limits
) -> PairedRecord:
    """Build both versions, run the test three times on each, and return the paired record."""
    if test_id.startswith("-") or ".." in test_id or "::" not in test_id:
        raise SandboxError(f"not a pytest test ID: {test_id!r}")
    name = "diffwitness-" + recipe.repository.rsplit("/", 1)[1].lower()
    environment, environment_seconds = _timed_build(
        environment_dockerfile(recipe, before, cutoff), f"{name}-env:{before[:12]}")
    records: Dict[str, VersionRecord] = {}
    for side, commit in ((BEFORE, before), (AFTER, after)):
        tag = f"{name}:{commit[:12]}"
        # Refer to the environment by tag: a bare image ID is not a valid FROM.
        image, seconds = _timed_build(
            version_dockerfile(recipe, f"{name}-env:{before[:12]}", commit), tag)
        test_file = _read(image, "cat", f"{SOURCE}/{test_id.split('::')[0]}")
        conditions = {
            "platform": _read(image, "uname", "-sm").strip(),
            "python": _read(image, "python", "-VV").strip(),
            "python_image": recipe.python_image,
            "environment_image": environment,
            "package_cutoff": cutoff,
            "limits": repr(limits),
            "harness_sha256": hashlib.sha256(HARNESS.read_bytes()).hexdigest(),
        }
        records[side] = VersionRecord(
            side=side, pr=pr, test_id=test_id,
            test_sha256=hashlib.sha256(test_file.encode()).hexdigest(),
            commit=commit, image=image, build_seconds=seconds, conditions=conditions,
            packages=_packages(image, "/installed.txt"),
            declared_packages=_packages(image, "/declared.lock"),
            runs=repeat_test(image, test_id, limits),
        )
    return PairedRecord(records[BEFORE], records[AFTER], environment_seconds)
