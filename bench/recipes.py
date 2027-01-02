"""Hand-written build recipes for the 20 sampled PRs (milestone 1).

Each plan names the Python release, the requirement files and one existing test. The rules:
- Python: a version the project declared at the before commit, at the patch release current on
  the merge date.
- Packages: the project's own requirement files where they fit, plus only what the chosen test
  needs. uv limits every package to releases published by the merge date.
- Test: one of the project's own tests that existed before the PR, does not need the network or
  a server, and is as close to the changed code as such a test gets. "why" says how close. The
  test shows that the project builds and runs. It is not chosen to catch the PR's change.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from sandbox.project import Recipe
from sandbox.runner import Limits

_PYTHON = {
    "3.8.3-buster": "0919808810c11f09713ac50bd0c428f34a34029028f0b535020165659e39ec6a",
    "3.8.11-buster": "2a289cf6a2180556707fd5be4f2dbf86464e10f27af54f3d0fa4a1001f6898d0",
    "3.9.13-bullseye": "ad3d66018953141b57523c81919695d4c6611313c563c91591496212b5ca1ffd",
    "3.10.8-bullseye": "13e589d13f722d0175f760ed7d689ebd53a2888fc170cfb6d3be2e77e18cb2ee",
    "3.10.9-bullseye": "60d76c989e429c4af605ebc17806b319a0f265d833564f3e2a61fc7a23e810e8",
    "3.10.13-bookworm": "d5b1fbbc00fd3b55620a9314222498bebf09c4bf606425bf464709ed6a79f202",
    "3.11.3-bullseye": "13927a8172d13b6cdc87f50bf0a38ff4eceef05262f83870c9f6474d16117687",
    "3.11.8-bookworm": "e2ed446c899827ed992f8a5a8875fa0853fcab32581e61418b650322061aa3c4",
    "3.11.9-bookworm": "c95170ff7d59de63e9445d3d503644a635c1b8cb7f4fa99f19a1c76da92a849a",
    "3.11.10-bookworm": "5e5ef24d131e78708b5947823f2830ab42328132b6caff002bf6481d64b99593",
    "3.12.1-bookworm": "0ca7e92b1ed169c62683b131f49830fa198a2b9829e4741589bed83656ea7434",
    "3.12.2-bookworm": "20a673f2c7f7f895595f56c43cb8258681d939f65f62709b154190abeb8ae7e7",
    "3.12.4-bookworm": "40eb6aea06bc8f9f1bb1f8467dd1f06f57cb7eba38a70e65e2d26effeaf737e8",
    "3.12.5-bookworm": "abebed466ff3ede11c26e661d67bd6faebd58dfbd0bd8bd8b130be3730d2d35c",
    "3.12.7-bookworm": "78c6833ca878fd221957db5d580f7f2e9e31265b38656e97368caf23f12e24c8",
    "3.12.11-bookworm": "13c9584604a99ca134c4f41800f74ffc64ee6ac8cf555cf1e704a6087fc84f12",
}


def python(version: str) -> str:
    """The pinned Docker image for one Python release."""
    return f"python:{version}@sha256:{_PYTHON[version]}"


@dataclass(frozen=True)
class PairPlan:
    """The recipe and the one test chosen for a PR."""

    recipe: Recipe
    test_id: str
    why: str
    limits: Limits = Limits(seconds=180, memory_mib=2048, cpus=2, processes=256)
    test_file: Optional[str] = None  # when it differs from the path in test_id
    test_commit: Optional[str] = None  # where the test file comes from; default: before


@dataclass(frozen=True)
class RegressionPlan:
    """A test taken from a project's own fix, to reproduce a known regression."""

    pr: str
    plan: PairPlan
    fix_commit: str
    evidence: Tuple[str, ...]


GITHUB = "https://github.com/"
_CORE = "e0a97ec90d11d78647501848e987485f48ac319a"  # Home Assistant 2023.5.3
_ON_PATH = {"PYTHONPATH": "/src"}
_GRAPHRAG = {"PYTHONPATH": "/src", "POETRY_DYNAMIC_VERSIONING_BYPASS": "0.0.0"}
_PIPENV: Dict[str, Any] = dict(requirements=("pyproject.toml", "--extra", "tests"), install=True)
_PYMONGO: Dict[str, Any] = dict(
    python_image=python("3.12.7-bookworm"),
    requirements=("requirements.txt", "requirements/test.txt"),
    environment=_ON_PATH,
)

PLANS: Dict[str, PairPlan] = {
    GITHUB + "saltstack/salt/pull/62043": PairPlan(
        Recipe(
            GITHUB + "saltstack/salt", python("3.9.13-bullseye"),
            ("requirements/zeromq.txt", "requirements/pytest.txt"), _ON_PATH,
        ),
        "tests/pytests/unit/utils/jinja/test_salt_cache_loader.py::test_mockclient",
        "runs the changed line in SaltCacheLoader.file_client",
        # Salt's test setup refuses to start with a limit below 4096 open files.
        Limits(seconds=180, memory_mib=2048, cpus=2, processes=256, open_files=4096),
    ),
    GITHUB + "basnijholt/adaptive-lighting/pull/590": PairPlan(
        # A Home Assistant component. As in the project's own Dockerfile, its tests run inside a
        # Home Assistant checkout, here the release current on the merge date.
        Recipe(
            GITHUB + "basnijholt/adaptive-lighting", python("3.11.3-bullseye"),
            ("/core/requirements.txt", "/core/requirements_test.txt"), {"PYTHONPATH": "/core"},
            packages=(
                "PyTurboJPEG==1.6.7", "aiohttp_cors==0.7.0", "fnv-hash-fast==0.3.1",
                "ha-av==10.0.0", "hass-nabucasa==0.66.2", "hassil==1.0.6",
                "home-assistant-intents==2023.4.26", "numpy==1.23.2", "paho-mqtt==1.6.1",
                "psutil-home-assistant==0.0.1", "sqlalchemy==2.0.12", "zeroconf==0.58.2",
            ),
            prepare=(
                "git init -q /core && cd /core && git fetch -q --depth 1 "
                f"https://github.com/home-assistant/core {_CORE} && git checkout -q FETCH_HEAD "
                f"&& test \"$(git rev-parse HEAD)\" = {_CORE}",
            ),
            finish=(
                "ln -s /src/custom_components/adaptive_lighting "
                "/core/homeassistant/components/adaptive_lighting",
                "ln -s /src/tests /core/tests/components/adaptive_lighting",
            ),
            root="/core",
        ),
        "tests/components/adaptive_lighting/test_switch.py::test_adaptive_lighting_switches",
        "sets up the switches defined in the changed file",
        test_file="tests/test_switch.py",
    ),
    GITHUB + "pylint-dev/astroid/pull/2459": PairPlan(
        Recipe(GITHUB + "pylint-dev/astroid", python("3.12.4-bookworm"), ("pyproject.toml",),
               packages=("pytest",), install=True),
        "tests/test_nodes.py::AsStringTest::test_f_strings",
        "uses the f-string nodes the PR changes, but not the new inference",
    ),
    GITHUB + "cookiecutter/cookiecutter/pull/1997": PairPlan(
        Recipe(GITHUB + "cookiecutter/cookiecutter", python("3.12.2-bookworm"), ("setup.py",),
               packages=("pytest", "pytest-mock", "freezegun"), install=True),
        "tests/test_generate_files.py::test_generate_files",
        "generates a project through the changed generate.py",
    ),
    GITHUB + "sympy/sympy/pull/21589": PairPlan(
        Recipe(GITHUB + "sympy/sympy", python("3.8.11-buster"), ("setup.py",), _ON_PATH,
               packages=("pytest",)),
        "sympy/series/tests/test_limits.py::test_basic1",
        "computes limits, which the changed leading-term methods support",
    ),
    GITHUB + "pipecat-ai/pipecat/pull/2358": PairPlan(
        Recipe(GITHUB + "pipecat-ai/pipecat", python("3.12.11-bookworm"), ("pyproject.toml",),
               {"SETUPTOOLS_SCM_PRETEND_VERSION": "0.0.0", "NLTK_DATA": "/usr/share/nltk_data"},
               packages=("pytest~=8.4.1", "pytest-asyncio~=1.0.0", "pytest-aiohttp==1.1.0"),
               install=True,
               # Pipecat downloads this on import, and tests have no network.
               finish=("python -m nltk.downloader -q -d /usr/share/nltk_data punkt_tab",)),
        "tests/test_pipeline.py::TestPipeline::test_pipeline_single",
        "sends frames through the changed frame processor",
    ),
    GITHUB + "urwid/urwid/pull/809": PairPlan(
        Recipe(GITHUB + "urwid/urwid", python("3.12.2-bookworm"), ("pyproject.toml",),
               {"SETUPTOOLS_SCM_PRETEND_VERSION": "2.6.2"}, packages=("pytest",), install=True),
        "tests/test_text_layout.py::CalcBreaksTest::test_calc_breaks_utf8",
        "tests line breaking in the changed file, but not the ellipsis code",
    ),
    GITHUB + "pytest-dev/pytest/pull/11721": PairPlan(
        Recipe(GITHUB + "pytest-dev/pytest", python("3.12.1-bookworm"),
               ("setup.cfg", "--extra", "testing"),
               {"SETUPTOOLS_SCM_PRETEND_VERSION": "8.0.0rc2"}, install=True,
               pytest_options=("-o", "addopts=", "-p", "pytester")),
        "testing/test_session.py::TestNewSession::test_maxfail",
        "tests --maxfail, whose teardown handling the PR changes",
    ),
    GITHUB + "sympy/sympy/pull/19425": PairPlan(
        Recipe(GITHUB + "sympy/sympy", python("3.8.3-buster"), ("setup.py",), _ON_PATH,
               packages=("pytest",)),
        "sympy/printing/tests/test_latex.py::test_latex_basic",
        "tests LaTeX printing, which the PR refactors",
    ),
    GITHUB + "pytest-dev/pytest-xdist/pull/824": PairPlan(
        Recipe(GITHUB + "pytest-dev/pytest-xdist", python("3.10.8-bullseye"),
               ("setup.cfg", "--extra", "testing"),
               {"SETUPTOOLS_SCM_PRETEND_VERSION": "3.0.0"}, install=True,
               pytest_options=("-o", "addopts=", "-p", "pytester")),
        "testing/test_looponfail.py::TestStatRecorder::test_filechange",
        "tests StatRecorder, which the PR moves to pathlib",
    ),
    GITHUB + "microsoft/graphrag/pull/1179": PairPlan(
        Recipe(GITHUB + "microsoft/graphrag", python("3.11.10-bookworm"), ("pyproject.toml",),
               _GRAPHRAG, packages=("pytest>=8.3.2,<9", "pytest-asyncio>=0.24,<0.25")),
        "tests/verbs/test_create_final_communities.py::test_create_final_communities",
        "runs the workflow the PR rewrites",
    ),
    GITHUB + "mongodb/mongo-python-driver/pull/1979": PairPlan(
        Recipe(GITHUB + "mongodb/mongo-python-driver", **_PYMONGO),
        "test/test_client.py::ClientUnitTest::test_keyword_arg_defaults",
        "creates the changed MongoClient; the tests of the change itself need a server",
    ),
    GITHUB + "ManimCommunity/manim/pull/3524": PairPlan(
        Recipe(GITHUB + "ManimCommunity/manim", python("3.11.8-bookworm"), ("pyproject.toml",),
               packages=("pytest>=7.4.3,<8",),
               system_packages=("libpango1.0-dev", "libcairo2-dev", "libgl1", "libegl1", "ffmpeg"),
               install=True,
               # -q: Manim's setup opens a display to print the report header, and there is none.
               pytest_options=("-o", "addopts=", "-q")),
        "tests/test_config.py::test_tempconfig",
        "imports manim, which runs the changed plugin loading",
    ),
    GITHUB + "minio/minio-py/pull/1253": PairPlan(
        Recipe(GITHUB + "minio/minio-py", python("3.10.9-bullseye"), ("setup.py",), _ON_PATH,
               packages=("pytest",)),
        "tests/unit/list_buckets_test.py::ListBucketsTest::test_list_buckets_works",
        "uses the client class in the changed api.py",
    ),
    GITHUB + "pypa/pipenv/pull/6208": PairPlan(
        Recipe(GITHUB + "pypa/pipenv", python("3.12.5-bookworm"), **_PIPENV),
        "tests/unit/test_utils.py::test_convert_deps_to_pip_star_specifier",
        "the recorded pair changes only a news file, so no test can reach a change",
    ),
    GITHUB + "pypa/pipenv/pull/6178": PairPlan(
        Recipe(GITHUB + "pypa/pipenv", python("3.12.4-bookworm"), **_PIPENV),
        "tests/unit/test_utils.py::test_convert_deps_to_pip_star_specifier",
        "the recorded pair changes only a news file, so no test can reach a change",
    ),
    GITHUB + "mongodb/mongo-python-driver/pull/1951": PairPlan(
        Recipe(GITHUB + "mongodb/mongo-python-driver", **_PYMONGO),
        "test/test_bson.py::TestBSON::test_basic_decode",
        "the PR changes only CI configuration, so no test can reach the change",
    ),
    GITHUB + "huggingface/datasets/pull/6165": PairPlan(
        Recipe(GITHUB + "huggingface/datasets", python("3.10.13-bookworm"), ("setup.py",),
               {"HF_HOME": "/tmp/huggingface"}, packages=("pytest",), install=True),
        "tests/test_iterable_dataset.py::test_arrow_examples_iterable",
        "iterates over a class in the changed file",
    ),
    GITHUB + "tortoise/tortoise-orm/pull/1756": PairPlan(
        Recipe(GITHUB + "tortoise/tortoise-orm", python("3.12.7-bookworm"), ("pyproject.toml",),
               # Tortoise's own setting for the test database; the default tries to delete a file
               # from the source folder, which is read-only here.
               {"TORTOISE_TEST_DB": "sqlite:///tmp/test.sqlite3"},
               packages=("pytest", "pytest-asyncio>=0.23.6,<0.24", "pydantic>=2,!=2.7.0"),
               install=True),
        "tests/test_queryset.py::TestQueryset::test_first",
        "tests first(), the sibling of the last() method the PR adds",
    ),
    GITHUB + "microsoft/graphrag/pull/783": PairPlan(
        Recipe(GITHUB + "microsoft/graphrag", python("3.11.9-bookworm"), ("pyproject.toml",),
               _GRAPHRAG, packages=("pytest>=8.3.2,<9", "pytest-asyncio>=0.23.4,<0.24")),
        "tests/unit/indexing/graph/extractors/community_reports/test_sort_context.py"
        "::test_sort_context",
        "tests community reports; no existing test covers the changed file",
    ),
}

# The main module of each repository above, for the check that images hold the PR's own code.
# The Home Assistant component runs inside Home Assistant, through a link to the PR's source.
MODULES: Dict[str, str] = {
    "ManimCommunity/manim": "manim",
    "basnijholt/adaptive-lighting": "homeassistant.components.adaptive_lighting",
    "cookiecutter/cookiecutter": "cookiecutter", "huggingface/datasets": "datasets",
    "minio/minio-py": "minio", "mongodb/mongo-python-driver": "pymongo",
    "pipecat-ai/pipecat": "pipecat", "pylint-dev/astroid": "astroid", "pypa/pipenv": "pipenv",
    "pytest-dev/pytest": "_pytest", "pytest-dev/pytest-xdist": "xdist", "saltstack/salt": "salt",
    "sympy/sympy": "sympy", "tortoise/tortoise-orm": "tortoise", "urwid/urwid": "urwid",
}

# Where the benchmark's before and after commits do not match the PR (DECISIONS.md D27).
_LAST_COMMIT_ONLY = "the recorded pair covers only the PR's last commit"
_UNRELATED = "the recorded pair also contains unrelated upstream changes"
PAIR_NOTES: Dict[str, str] = {
    GITHUB + "saltstack/salt/pull/62043": _LAST_COMMIT_ONLY,
    GITHUB + "pypa/pipenv/pull/6208": _LAST_COMMIT_ONLY,
    GITHUB + "pypa/pipenv/pull/6178": _LAST_COMMIT_ONLY,
    GITHUB + "sympy/sympy/pull/21589": _UNRELATED,
    GITHUB + "sympy/sympy/pull/19425": _UNRELATED,
    GITHUB + "pipecat-ai/pipecat/pull/2358": "the recorded pair differs from the PR by one line",
}

# Causes named by hand after reading the recorded error.
FAILURE_CAUSES: Dict[str, str] = {
    GITHUB + "microsoft/graphrag/pull/1179":
        "a required package version no longer exists: lancedb 0.13 was removed from PyPI",
    GITHUB + "microsoft/graphrag/pull/783":
        "a required package version no longer exists: lancedb 0.11 was removed from PyPI",
}

_REGRESSION_PR = GITHUB + "sympy/sympy/pull/19425"
_FIX = "a195147bd74f01966ba871c37d2d7f01432dcc1e"
REGRESSION = RegressionPlan(
    pr=_REGRESSION_PR,
    plan=PairPlan(
        PLANS[_REGRESSION_PR].recipe,
        "sympy/core/tests/test_basic.py::test_immutable",
        "added by the project's own fix for the regression",
        test_commit=_FIX,
    ),
    fix_commit=_FIX,
    evidence=(GITHUB + "sympy/sympy/issues/20567", GITHUB + "sympy/sympy/pull/20591"),
)
