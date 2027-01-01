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
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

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
BUILD_SECONDS = 1500  # per image; v2 allows 30 minutes for one PR
ENVIRONMENT = "environment"
_CUTOFF = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


@dataclass(frozen=True)
class Recipe:
    """How to build one project. Written by hand and reviewed; never taken from a PR."""

    repository: str  # https://github.com/owner/name
    python_image: str  # pinned by digest
    requirements: Sequence[str]  # arguments to `uv pip compile`, relative to the source
    environment: Mapping[str, str] = field(default_factory=dict)
    packages: Sequence[str] = ()  # extra requirements, such as pytest, that no file declares
    system_packages: Sequence[str] = ()  # Debian packages
    prepare: Sequence[str] = ()  # shell commands before packages are resolved
    install: bool = False  # install the project itself (editable, without dependencies)
    finish: Sequence[str] = ()  # shell commands after each version's source is in place
    root: str = SOURCE  # where pytest runs
    # Clear the project's default pytest options: coverage, parallel workers and report files
    # do not work for one test on a read-only file system.
    pytest_options: Sequence[str] = ("-o", "addopts=")

    def __post_init__(self) -> None:
        if not re.match(r"^https://github\.com/[\w.-]+/[\w.-]+$", self.repository):
            raise SandboxError(f"not a GitHub repository: {self.repository!r}")
        if "@sha256:" not in self.python_image:
            raise SandboxError("the Python image must be pinned by digest")
        values = [self.python_image, *self.requirements]
        values += [text for pair in self.environment.items() for text in pair]
        values += [*self.system_packages, self.root, *self.pytest_options]
        for value in values:
            if _SAFE.match(value) is None:
                raise SandboxError(f"unsafe value in recipe: {value!r}")
        for line in [*self.packages, *self.prepare, *self.finish]:
            if not line or "\n" in line or "\r" in line or line.endswith("\\"):
                raise SandboxError(f"recipe lines must be single lines: {line!r}")


class BuildFailure(SandboxError):
    """A build step failed. Keeps the stage and the time spent on every stage so far."""

    def __init__(self, stage: str, seconds: Mapping[str, float], detail: str) -> None:
        super().__init__(f"{stage} build failed: {detail}")
        self.stage = stage
        self.seconds = dict(seconds)
        self.detail = detail


def _fetch(repository: str, commit: str) -> str:
    return (f"RUN git init -q {SOURCE} && cd {SOURCE} && git fetch -q --depth 1 {repository} "
            f"{commit} && git checkout -q FETCH_HEAD && test \"$(git rev-parse HEAD)\" = {commit}\n")


def _compile(recipe: Recipe, output: str) -> str:
    return (f"RUN cd {SOURCE} && uv pip compile -q --no-header --no-annotate "
            f"{' '.join(recipe.requirements)} /extra.in -o {output}\n")


def environment_dockerfile(recipe: Recipe, before: str, cutoff: str) -> str:
    """Python plus the packages the before version needed on the cutoff date. No project code."""
    if not _COMMIT.match(before) or not _CUTOFF.match(cutoff):
        raise SandboxError(f"bad commit or cutoff: {before!r}, {cutoff!r}")
    variables = "".join(f"ENV {k}={v}\n" for k, v in sorted(recipe.environment.items()))
    if recipe.system_packages:
        variables += ("RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends "
                      f"{' '.join(recipe.system_packages)} && rm -rf /var/lib/apt/lists/*\n")
    variables += "".join(f"RUN {line}\n" for line in recipe.prepare)
    return (
        f"FROM {UV_IMAGE} AS uv\n"
        f"FROM {recipe.python_image} AS base\n"
        "COPY --from=uv /uv /usr/local/bin/uv\n"
        "COPY extra.in /extra.in\n"
        f"ENV UV_SYSTEM_PYTHON=1 UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never UV_EXCLUDE_NEWER={cutoff}\n"
        f"{variables}"
        "FROM base AS resolve\n"
        f"{_fetch(recipe.repository, before)}"
        f"{_compile(recipe, '/environment.lock')}"
        "FROM base\n"
        "COPY --from=resolve /environment.lock /environment.lock\n"
        "RUN uv pip install -q -r /environment.lock && uv pip freeze -q > /installed.txt\n"
        # Some projects look up the current user's name, so the sandbox user needs one.
        f"RUN useradd --uid {SANDBOX_USER.split(':')[0]} --no-create-home --home-dir /tmp "
        "--shell /usr/sbin/nologin sandbox\n"
    )


def version_dockerfile(
    recipe: Recipe, environment_image: str, commit: str, test_commit: Optional[str] = None,
    test_file: str = "",
) -> str:
    """The shared environment plus the project's source at one commit.

    The test file always comes from test_commit, so both versions run the same test. Without a
    test_commit, the source stays exactly as it is at the commit.
    """
    if not _COMMIT.match(commit):
        raise SandboxError(f"bad commit: {commit!r}")
    shared_test = ""
    if test_commit is not None:
        if not _COMMIT.match(test_commit):
            raise SandboxError(f"bad commit: {test_commit!r}")
        if not _SAFE.match(test_file) or test_file.startswith(("-", "/")) or ".." in test_file:
            raise SandboxError(f"bad test file: {test_file!r}")
        shared_test = (f"RUN cd {SOURCE} && git fetch -q --depth 1 {recipe.repository} "
                       f"{test_commit} && git checkout -q {test_commit} -- {test_file}\n")
    install = f"RUN uv pip install -q --no-deps -e {SOURCE}\n" if recipe.install else ""
    return (
        f"FROM {environment_image}\n"
        f"{_fetch(recipe.repository, commit)}"
        f"{_compile(recipe, '/declared.lock')}"
        f"{shared_test}"
        f"{install}"
        + "".join(f"RUN {line}\n" for line in recipe.finish)
    )


def build_files(
    recipe: Recipe, before: str, after: str, cutoff: str, test_id: str,
    test_commit: Optional[str] = None, test_file: Optional[str] = None,
) -> Dict[str, str]:
    """Every build file run_pair would use, by stage. Lets callers detect changed inputs."""
    test_commit, test_file = test_commit or before, test_file or test_id.split("::")[0]
    return {
        ENVIRONMENT: environment_dockerfile(recipe, before, cutoff),
        **{side: version_dockerfile(recipe, "environment", commit, test_commit, test_file)
           for side, commit in ((BEFORE, before), (AFTER, after))},
    }


def _timed_build(
    recipe: Recipe, stage: str, dockerfile: str, tag: str, seconds: Dict[str, float]
) -> str:
    files = {"Dockerfile": dockerfile.encode(),
             "extra.in": "".join(f"{line}\n" for line in recipe.packages).encode()}
    started = time.monotonic()
    try:
        return build_image(files, tag, timeout=BUILD_SECONDS, no_cache=True)
    except SandboxError as error:
        raise BuildFailure(
            stage, {**seconds, stage: round(time.monotonic() - started, 1)}, str(error)) from error
    finally:
        seconds[stage] = round(time.monotonic() - started, 1)


def build_versions(
    recipe: Recipe, before: str, after: str, cutoff: str
) -> Tuple[Dict[str, str], Dict[str, float]]:
    """Build the environment and both versions, and run nothing. Returns images and seconds.

    Raises BuildFailure, which names the stage that failed.
    """
    name = "diffwitness-" + recipe.repository.rsplit("/", 1)[1].lower()
    seconds: Dict[str, float] = {}
    environment_tag = f"{name}-env:{before[:12]}"
    images = {ENVIRONMENT: _timed_build(
        recipe, ENVIRONMENT, environment_dockerfile(recipe, before, cutoff), environment_tag,
        seconds)}
    for side, commit in ((BEFORE, before), (AFTER, after)):
        dockerfile = version_dockerfile(recipe, environment_tag, commit)
        images[side] = _timed_build(
            recipe, side, dockerfile, f"{name}:{commit[:12]}-{side}-source", seconds)
    return images, seconds


def _read(image: str, *command: str) -> str:
    result = run_in_sandbox(image, list(command))
    if result.outcome is not Outcome.EXITED or result.exit_code != 0:
        raise SandboxError(f"could not run {command} in {image}: {result.stderr[-500:]!r}")
    return result.stdout.decode("utf-8")


def _packages(image: str, path: str) -> List[str]:
    return sorted(x for x in _read(image, "cat", path).splitlines() if x and x[0] not in "#-")


def repeat_test(
    image: str, test_id: str, limits: Limits, root: str = SOURCE, options: Sequence[str] = ()
) -> List[TestRun]:
    """Run one test RUNS_PER_VERSION times, each in a new container, in order."""
    harness = {HARNESS.name: HARNESS.read_bytes()}
    runs = []
    for number in range(1, RUNS_PER_VERSION + 1):
        token = secrets.token_hex(16)
        command = ["python", f"{WORK_DIRECTORY}/{HARNESS.name}", token, root, test_id,
                   *options]
        runs.append(read_run(number, run_in_sandbox(image, command, harness, limits), token))
    return runs


def run_pair(
    recipe: Recipe, pr: str, before: str, after: str, cutoff: str, test_id: str, limits: Limits,
    test_commit: Optional[str] = None, test_file: Optional[str] = None,
) -> PairedRecord:
    """Build both versions, run the test three times on each, and return the paired record.

    test_commit says which commit the test file comes from (default: before). test_file is its
    path in the repository, when that differs from the path in test_id. Raises BuildFailure
    if a build fails.
    """
    test_commit = test_commit or before
    test_file = test_file or test_id.split("::")[0]
    if test_id.startswith("-") or ".." in test_id or "::" not in test_id:
        raise SandboxError(f"not a pytest test ID: {test_id!r}")
    name = "diffwitness-" + recipe.repository.rsplit("/", 1)[1].lower()
    seconds: Dict[str, float] = {}
    environment_tag = f"{name}-env:{before[:12]}"
    environment = _timed_build(
        recipe, ENVIRONMENT, environment_dockerfile(recipe, before, cutoff), environment_tag, seconds)
    records: Dict[str, VersionRecord] = {}
    for side, commit in ((BEFORE, before), (AFTER, after)):
        tag = f"{name}:{commit[:12]}-{side}-{test_commit[:12]}"
        # Refer to the environment by tag: a bare image ID is not a valid FROM.
        dockerfile = version_dockerfile(recipe, environment_tag, commit, test_commit, test_file)
        image = _timed_build(recipe, side, dockerfile, tag, seconds)
        test_text = _read(image, "cat", f"{SOURCE}/{test_file}")
        conditions = {
            "platform": _read(image, "uname", "-sm").strip(),
            "python": _read(image, "python", "-VV").strip(),
            "python_image": recipe.python_image,
            "environment_image": environment,
            "package_cutoff": cutoff,
            "limits": repr(limits),
            "harness_sha256": hashlib.sha256(HARNESS.read_bytes()).hexdigest(),
            "test_file_from": test_commit,
            "pytest_options": " ".join(recipe.pytest_options),
        }
        records[side] = VersionRecord(
            side=side, pr=pr, test_id=test_id,
            test_sha256=hashlib.sha256(test_text.encode()).hexdigest(),
            commit=commit, image=image, build_seconds=seconds[side], conditions=conditions,
            packages=_packages(image, "/installed.txt"),
            declared_packages=_packages(image, "/declared.lock"),
            runs=repeat_test(image, test_id, limits, recipe.root, recipe.pytest_options),
        )
    return PairedRecord(records[BEFORE], records[AFTER], seconds[ENVIRONMENT])
