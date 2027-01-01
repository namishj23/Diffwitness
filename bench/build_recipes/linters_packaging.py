"""Build recipes for the linting, packaging and command-line projects."""

from __future__ import annotations

from typing import Dict, Tuple

from bench.build_recipes import BuildPlan
from bench.recipes import GITHUB, python
from sandbox.project import Recipe

_PYTHON = {
    "3.6.2-stretch": "41a2fdb3b69ef66ca74a597479a5b6dee643580f307885ecadcfbb4584887663",
    "3.10.0-bullseye": "a1a7da3ab806caa71e012259780b916c152cf4c382335e8ee03b52e5d455c2b6",
    "3.10.1-bullseye": "f6a1858fa3e5a6c2c26dde5f184ae8e8eea5568897db4e5e5f5101703cdd4add",
    "3.10.2-bullseye": "122cd2f55639e0d2e1d191b7cccb720c0ece586e2b4e8ab5fd98cc6bcad03a25",
    "3.10.5-bullseye": "af97a1a117a4a48a42d7f7eadfdc0add452d3c7555112528bcd207ff88b2a524",
    "3.10.6-bullseye": "3544b58882a63ce7c2ddbc1165c5fcd8b2b86e216aa4e835ed7eb78cbc3eba59",
    "3.10.7-bullseye": "234b63accb43e9af2fc01f3916e7950974aba9254898bc2081e5d295de657b7d",
    "3.11.0-bullseye": "d7d20249ea6c872f67a760fd05ba0f06c5c4ae3debfb48dcc5582bad570cb44c",
    "3.12.0-bookworm": "5eba34eb667213abb09a4c470365180d5706076f76945e49b963ac15d428a684",
}


def _python(version: str) -> str:
    return f"python:{version}@sha256:{_PYTHON[version]}"


_ON_PATH = {"PYTHONPATH": "/src"}
# setuptools before 64 (August 2022) has no editable install that uv can use. pip, from the image,
# still knows the older way.
_PIP_EDITABLE = "python -m pip install -q --no-deps -e /src"
# The library and dictionary behind pyenchant, for pylint's spelling checker.
_SPELLING = ("libenchant-2-2", "hunspell-en-us")
_PYLINT = ("pylint", "pylint.lint")  # pylint.lint loads astroid
_SETUP_CFG = ("setup.cfg",)
_EXTRAS = ("pyproject.toml", "--extra", "testutils", "--extra", "spelling")


def _pylint_older(image: str, requirements: Tuple[str, ...], *packages: str) -> BuildPlan:
    """pylint before 2023. packages repeats requirements_test_min.txt, which uv cannot read here:
    it also lists pylint itself as an editable install."""
    return BuildPlan(
        Recipe(GITHUB + "pylint-dev/pylint", image, requirements, packages=packages,
               system_packages=_SPELLING, finish=(_PIP_EDITABLE,)),
        _PYLINT)


def _pylint(image: str) -> BuildPlan:
    """pylint since 2024. Its test requirements pin astroid and include both of its extras."""
    return BuildPlan(
        Recipe(GITHUB + "pylint-dev/pylint", image,
               ("requirements_test_min.txt", "--no-emit-package", "pylint"),
               system_packages=_SPELLING, install=True),
        _PYLINT)


def _pipenv(image: str) -> BuildPlan:
    return BuildPlan(
        Recipe(GITHUB + "pypa/pipenv", image, ("pyproject.toml", "--extra", "tests"),
               install=True),
        ("pipenv",))


PLANS: Dict[str, BuildPlan] = {
    GITHUB + "pylint-dev/pylint/pull/5158": _pylint_older(
        _python("3.10.0-bullseye"), _SETUP_CFG,
        "astroid==2.8.2", "pytest~=6.2", "pytest-benchmark~=3.4", "pyenchant~=3.2"),
    GITHUB + "pylint-dev/pylint/pull/5201": _pylint_older(
        _python("3.10.0-bullseye"), _SETUP_CFG,
        "astroid==2.8.3", "pytest~=6.2", "pytest-benchmark~=3.4", "pyenchant~=3.2"),
    GITHUB + "pylint-dev/pylint/pull/5402": _pylint_older(
        _python("3.10.1-bullseye"), _SETUP_CFG,
        "astroid==2.9.0", "pytest~=6.2", "pytest-benchmark~=3.4", "gitpython>3", "pyenchant~=3.2"),
    GITHUB + "pylint-dev/pylint/pull/5662": _pylint_older(
        _python("3.10.1-bullseye"), _SETUP_CFG,
        "astroid==2.9.3", "pytest~=6.2", "pytest-benchmark~=3.4", "gitpython>3", "pyenchant~=3.2"),
    GITHUB + "pylint-dev/pylint/pull/5640": _pylint_older(
        _python("3.10.2-bullseye"), _SETUP_CFG,
        "astroid==2.9.3", "pytest~=6.2", "pytest-benchmark~=3.4", "gitpython>3", "pyenchant~=3.2"),
    GITHUB + "pylint-dev/pylint/pull/7036": _pylint_older(
        _python("3.10.5-bullseye"), _EXTRAS,
        "astroid==2.11.6", "typing-extensions~=4.2", "pytest~=7.1", "pytest-benchmark~=3.4",
        "pytest-timeout~=2.1", "requests"),
    GITHUB + "pylint-dev/pylint/pull/7386": _pylint_older(
        _python("3.10.6-bullseye"), _EXTRAS,
        "astroid==2.12.5", "typing-extensions~=4.3", "pytest~=7.1", "pytest-benchmark~=3.4",
        "pytest-timeout~=2.1", "towncrier~=21.9", "requests"),
    GITHUB + "pylint-dev/pylint/pull/7509": _pylint_older(
        _python("3.10.7-bullseye"), _EXTRAS,
        "astroid==2.12.10", "typing-extensions~=4.3", "pytest~=7.1", "pytest-benchmark~=3.4",
        "pytest-timeout~=2.1", "towncrier~=22.8", "requests"),
    GITHUB + "pylint-dev/pylint/pull/7520": _pylint_older(
        _python("3.11.0-bullseye"), _EXTRAS,
        "astroid==2.12.12", "typing-extensions~=4.4", "py~=1.11.0", "pytest~=7.2",
        "pytest-benchmark~=4.0", "pytest-timeout~=2.1", "towncrier~=22.8", "requests"),
    GITHUB + "pylint-dev/pylint/pull/9728": _pylint(python("3.12.4-bookworm")),
    GITHUB + "pylint-dev/pylint/pull/10044": _pylint(python("3.12.7-bookworm")),
    GITHUB + "pylint-dev/pylint/pull/10075": _pylint(python("3.12.7-bookworm")),
    GITHUB + "pylint-dev/astroid/pull/1617": BuildPlan(
        Recipe(GITHUB + "pylint-dev/astroid", _python("3.10.5-bullseye"),
               ("setup.cfg", "requirements_test_min.txt"),
               # requirements_test_brain.txt without PyQt6, which had no Linux arm64 wheel in
               # 2022, and without the packages that only hold types.
               packages=("attrs", "nose", "numpy>=1.17.0", "python-dateutil", "six"),
               finish=(_PIP_EDITABLE,)),
        ("astroid",)),
    GITHUB + "pex-tool/pex/pull/1811": BuildPlan(
        # Used from the source folder: its build tool, flit_core 2, has no editable install.
        Recipe(GITHUB + "pex-tool/pex", _python("3.10.5-bullseye"), ("pyproject.toml",), _ON_PATH,
               packages=("ansicolors==1.1.8", "pytest==6.2.5", "pkginfo==1.7.0")),  # tox.ini
        ("pex", "pex.bin.pex")),
    GITHUB + "pypa/pipenv/pull/6057": _pipenv(python("3.12.1-bookworm")),
    GITHUB + "pypa/pipenv/pull/6279": _pipenv(python("3.12.7-bookworm")),
    GITHUB + "pypa/setuptools-scm/pull/148": BuildPlan(
        # Python 3.6.0 was current on the merge date, but 3.6.2 is the first with an arm64 image.
        # The project has no requirements. uv cannot install it, because that needs setuptools
        # 40.8 (2019), so its own egg_info step registers its entry points in the source folder.
        # tox.ini also pins py==1.4.26, which pytest 3.0.6, current then, does not accept.
        Recipe(GITHUB + "pypa/setuptools-scm", _python("3.6.2-stretch"), (), _ON_PATH,
               packages=("pytest",), finish=("cd /src && python setup.py -q egg_info",)),
        ("setuptools_scm",)),
    GITHUB + "typeddjango/django-stubs/pull/1805": BuildPlan(
        Recipe(GITHUB + "typeddjango/django-stubs", _python("3.12.0-bookworm"),
               ("requirements.txt", "--no-emit-package", "django-stubs",
                "--no-emit-package", "django-stubs-ext"),
               install=True, finish=("uv pip install -q --no-deps -e /src/ext",)),
        ("mypy_django_plugin.main", "django_stubs_ext")),
    GITHUB + "coveragepy/coveragepy/pull/1851": BuildPlan(
        Recipe(GITHUB + "coveragepy/coveragepy", python("3.12.7-bookworm"),
               ("setup.py", "requirements/pytest.pip"), install=True,
               # Its tests read these archives, and the source folder is read-only later.
               finish=("cd /src && python igor.py zip_mods",)),
        # setup.py hides a failed compilation, so the import check names the compiled tracer.
        ("coverage", "coverage.tracer")),
    GITHUB + "GitGuardian/ggshield/pull/290": BuildPlan(
        Recipe(GITHUB + "GitGuardian/ggshield", python("3.9.13-bullseye"), ("setup.py",),
               # The test packages and the tighter pins of its Pipfile.
               packages=("pygitguardian>=1.3.5,<1.4.0", "typeguard>=2.13.3,<2.14.0", "pytest",
                         "pytest-mock", "pytest-socket", "snapshottest", "vcrpy", "pyfakefs"),
               finish=(f"{_PIP_EDITABLE} --no-use-pep517",)),
        ("ggshield", "ggshield.cmd.main")),
    GITHUB + "sherlock-project/sherlock/pull/2111": BuildPlan(
        Recipe(GITHUB + "sherlock-project/sherlock", python("3.12.4-bookworm"),
               ("pyproject.toml",), packages=("pytest",), install=True),
        ("sherlock.sherlock",)),
}

CAUSES: Dict[str, str] = {}
