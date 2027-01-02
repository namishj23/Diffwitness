"""Build recipes: DVC, DataLad, Salt, Meltano SDK, marshmallow, apispec, RDFLib and PyMongo.

Written from each project's own files at the before commit. The rules are in this package's
docstring; where a recipe departs from them, the comment beside it says so and why.
"""

from __future__ import annotations

from typing import Dict, Tuple

from bench.build_recipes import BuildPlan
from bench.recipes import GITHUB, python
from sandbox.project import Recipe

# Multi-platform digests. Docker Hub's tag page has none for the older tags (3.6.5, 3.7.4, 3.8.7,
# 3.9.4, 3.9.5, 3.9.12 and 3.10.4), so those come from the registry itself.
_IMAGES = {
    "3.6.5-stretch": "e848082d43737694694ab7054b9b41e2598af53ec8a9eaf43e2298c6f5e3873d",
    "3.7.4-buster": "a4a5652675afc5d78c16f351fa5fc0ce581b33e1406cf753d24c41cd15da2838",
    "3.8.7-buster": "2b0938fa260b4afd9c9f460b48de27e86113479e8668242f8034404c12ecc5a9",
    "3.9.4-buster": "8af54f7d06a851c3ea485094a46096a546bac63663d7bb50382e1c94499f2d90",
    "3.9.5-buster": "bb738a13e61033430204bc70344a87f4db911c024bb5374d71dd94646ac46d67",
    "3.9.12-bullseye": "76fe1cd08db04656b7d47dd9b9e888b037ba40f46679996c0782c099312ac4fe",
    "3.10.4-bullseye": "86862fd2ad17902cc3a95b7effd257dfd043151f05d280170bdd6ff34f7bc78b",
    "3.10.6-bullseye": "3544b58882a63ce7c2ddbc1165c5fcd8b2b86e216aa4e835ed7eb78cbc3eba59",
    "3.11.2-bullseye": "21ce92a075cf9c454a936f925e058b4d8fc0cfc7a05b9e877bed4687c51a5658",
    "3.11.4-bookworm": "d7df302a1bcf4db50650da79c174f5d8d973fa4753e0275696644c5bdb477c00",
    "3.13.1-bookworm": "331d6556baf032897f36a9ef4b52688d7f4809d14927dab9fb2400651e4aaa89",
    "3.13.3-bookworm": "be97a205ac2f0d0662cc312d5cfeb835129f23dd9bc9559e02d686656af1bd52",
    "3.13.11-bookworm": "b3ad23176613a34fcd715a28da314a0cbbd230dcc68798efb80ec30292b2a683",
}


def _image(version: str) -> str:
    return f"python:{version}@sha256:{_IMAGES[version]}"


_ON_PATH = {"PYTHONPATH": "/src"}

# uv installs an editable project only if its setuptools supports that (64, August 2022). Before
# then the image's own pip does it, offline. The tests start the installed commands.
_PIP_EDITABLE = "pip install -q --no-deps --no-build-isolation -e /src"

# --- DVC ---------------------------------------------------------------------------------------

_DVC = GITHUB + "treeverse/dvc"
_DVC_IMPORTS = ("dvc", "dvc.repo")

# In 2021 pygit2 had no arm64 wheels, and it needs libgit2 1.1, which Debian buster does not have.
# So the recipe builds libgit2 1.1.0 from its own repository at that tag's commit.
_LIBGIT2_COMMIT = "7f4fa178629d559c037a1f72f79f79af9c1ef8ce"
_LIBGIT2 = (
    "git init -q /opt/libgit2 && cd /opt/libgit2 && git fetch -q --depth 1 "
    f"https://github.com/libgit2/libgit2 {_LIBGIT2_COMMIT} && git checkout -q FETCH_HEAD "
    f"&& test \"$(git rev-parse HEAD)\" = {_LIBGIT2_COMMIT}",
    "python -m venv /opt/cmake && /opt/cmake/bin/pip install -q cmake==3.18.4.post1 "
    "&& cd /opt/libgit2 && /opt/cmake/bin/cmake -B build -DBUILD_CLAR=OFF "
    "&& /opt/cmake/bin/cmake --build build --target install && ldconfig",
)


def _overrides(*lines: str) -> str:
    """Write the file that UV_OVERRIDE names: what uv uses instead of what packages ask for."""
    return f"printf '%s\\n' {' '.join(chr(34) + line + chr(34) for line in lines)} > /override.txt"


_OVERRIDE = {"UV_OVERRIDE": "/override.txt"}
_NEVER = "; python_version < '3'"  # as an override, this leaves the package out


def _dvc(image: str, version: str, *also_left_out: str, file: str = "pyproject.toml",
         install: str = "env -u UV_OVERRIDE uv pip install -q --no-deps -e /src",
         packages: Tuple[str, ...] = ()) -> BuildPlan:
    """DVC with its sibling packages and its "tests" extra.

    The extra needs dvc-ssh, which needs dvc itself. Without the override, uv would install some
    DVC from PyPI beside this one, in three PRs the 0.10.2 of 2018 with its own dependencies.
    version is the last release before the before commit, because the fetched source has no tags.
    """
    left_out = tuple(name + _NEVER for name in ("dvc", *also_left_out))
    return BuildPlan(
        Recipe(_DVC, image, (file, "--extra", "tests"),
               {"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_DVC": version, **_OVERRIDE},
               packages=packages, prepare=(_overrides(*left_out),), finish=(install,)),
        _DVC_IMPORTS,
    )


# --- The other projects ------------------------------------------------------------------------

_DATALAD = GITHUB + "datalad/datalad"
_SALT = GITHUB + "saltstack/salt"
_SDK = GITHUB + "meltano/sdk"
_MARSHMALLOW = GITHUB + "marshmallow-code/marshmallow"
_APISPEC = GITHUB + "marshmallow-code/apispec"
_RDFLIB = GITHUB + "RDFLib/rdflib"
_PYMONGO = GITHUB + "mongodb/mongo-python-driver"


def _salt(image: str) -> BuildPlan:
    # Limited to the versions in Salt's own CI list. In 2021 the newest pytest-salt-factories no
    # longer had a module that Salt's conftest imports, so no test could have run.
    return BuildPlan(
        Recipe(_SALT, _image(image),
               ("requirements/zeromq.txt", "requirements/pytest.txt",
                "-c", "requirements/static/ci/py3.9/linux.txt"), _ON_PATH),
        ("salt", "salt.minion"),
    )


def _marshmallow() -> BuildPlan:
    return BuildPlan(
        Recipe(_MARSHMALLOW, _image("3.13.1-bookworm"), ("pyproject.toml", "--extra", "tests"),
               install=True),
        ("marshmallow",),
    )


def _rdflib(image: str, *extras: str) -> BuildPlan:
    options = tuple(text for name in extras for text in ("--extra", name))
    return BuildPlan(
        # The pytest range is the one in the project's Poetry group "tests", which uv cannot read.
        Recipe(_RDFLIB, python(image), ("pyproject.toml", *options),
               packages=("pytest>=7.1.3,<9.0.0",), install=True),
        ("rdflib",),
    )


def _pymongo(image: str) -> BuildPlan:
    return BuildPlan(
        # Installing it compiles the C extensions. A failed compilation is only a warning, so the
        # import check loads both of them.
        Recipe(_PYMONGO, python(image), ("requirements.txt", "requirements/test.txt"),
               install=True),
        ("pymongo", "gridfs", "bson._cbson", "pymongo._cmessage"),
    )


PLANS: Dict[str, BuildPlan] = {
    _DVC + "/pull/5403": BuildPlan(
        # It pins moto 1.3.16.dev122, a test package that is no longer on PyPI, and its conftest
        # imports moto. 1.3.16 (September 2020) is the newest release by the merge date. uv skips
        # pylint 2.5.3, whose metadata says ">=3.5.*". It is only a linter, so it is left out.
        Recipe(_DVC, _image("3.8.7-buster"), ("setup.py", "--extra", "tests"), _OVERRIDE,
               prepare=(*_LIBGIT2, _overrides("moto==1.3.16", "pylint" + _NEVER)),
               finish=(f"{_PIP_EDITABLE} --no-use-pep517",)),
        (*_DVC_IMPORTS, "pygit2", "moto"),
    ),
    _DVC + "/pull/5812": BuildPlan(
        Recipe(_DVC, _image("3.9.5-buster"), ("setup.py", "--extra", "tests"), prepare=_LIBGIT2,
               finish=(f"{_PIP_EDITABLE} --no-use-pep517",)),
        (*_DVC_IMPORTS, "pygit2"),
    ),
    _DVC + "/pull/7724": _dvc(
        _image("3.10.4-bullseye"), "2.10.2", file="setup.cfg", install=_PIP_EDITABLE,
        packages=("setuptools_scm[toml]>=6.3.1", "setuptools_scm_git_archive==1.1", "wheel")),
    _DVC + "/pull/8067": _dvc(
        _image("3.10.6-bullseye"), "2.16.0", file="setup.cfg", install=_PIP_EDITABLE,
        packages=("setuptools_scm[toml]>=7", "wheel")),
    _DVC + "/pull/8024": _dvc(_image("3.10.6-bullseye"), "2.19.0", file="setup.cfg"),
    _DVC + "/pull/9041": _dvc(_image("3.11.2-bullseye"), "2.45.0"),
    _DVC + "/pull/9146": _dvc(_image("3.11.2-bullseye"), "2.51.0"),
    _DVC + "/pull/9246": _dvc(_image("3.11.2-bullseye"), "2.52.0"),
    _DVC + "/pull/9170": _dvc(python("3.11.3-bullseye"), "2.54.0"),
    _DVC + "/pull/9391": _dvc(python("3.11.3-bullseye"), "2.56.0"),
    _DVC + "/pull/9271": _dvc(python("3.11.3-bullseye"), "2.58.0"),
    _DVC + "/pull/9424": _dvc(_image("3.11.4-bookworm"), "3.0.0a2"),
    # Its "tests" extra lists uv, for benchmarks only. Installing it would replace the uv that
    # builds these images.
    _DVC + "/pull/10923": _dvc(_image("3.13.11-bookworm"), "3.64.2", "uv"),
    _DATALAD + "/pull/3746": BuildPlan(
        # requirements.txt is ".[full]". DataLad runs git-annex; exempi is for the XMP extractor.
        # Debian buster now lives only on the archive server, so system_packages cannot be used.
        Recipe(_DATALAD, _image("3.7.4-buster"),
               ("requirements.txt", "--no-emit-package", "datalad"), packages=("pytest",),
               prepare=(
                   "echo 'deb http://archive.debian.org/debian buster main' "
                   "> /etc/apt/sources.list && apt-get update -qq && apt-get install -y -qq "
                   "--no-install-recommends git-annex libexempi8 "
                   "&& rm -rf /var/lib/apt/lists/*",
               ),
               finish=(_PIP_EDITABLE,)),
        ("datalad", "datalad.api"),
    ),
    _SALT + "/pull/59943": _salt("3.9.4-buster"),
    _SALT + "/pull/61896": _salt("3.9.12-bullseye"),
    _SDK + "/pull/1752": BuildPlan(
        # The packages are the test dependencies of its noxfile, in the ranges of its Poetry group
        # "dev", which uv cannot read.
        Recipe(_SDK, _image("3.11.4-bookworm"),
               ("pyproject.toml", "--extra", "testing", "--extra", "s3"),
               packages=("coverage[toml]>=7.2,<8", "pytest-snapshot>=0.9.0,<0.10",
                         "freezegun>=1.2.2,<2", "pandas", "pyarrow>=11,<13",
                         "requests-mock>=1.10.0,<2", "cookiecutter>=2.1.1,<3"),
               install=True),
        ("singer_sdk",),
    ),
    _SDK + "/pull/3023": BuildPlan(
        # The group and extras of its noxfile's test session.
        Recipe(_SDK, _image("3.13.3-bookworm"),
               ("pyproject.toml", "--group", "testing", "--extra", "faker", "--extra", "jwt",
                "--extra", "msgspec", "--extra", "parquet", "--extra", "s3"),
               {"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_SINGER_SDK": "0.46.4"}, install=True),
        ("singer_sdk",),
    ),
    _MARSHMALLOW + "/pull/1632": _marshmallow(),
    _MARSHMALLOW + "/pull/2771": _marshmallow(),
    _APISPEC + "/pull/223": BuildPlan(
        Recipe(_APISPEC, _image("3.6.5-stretch"), ("setup.py", "dev-requirements.txt"), _ON_PATH,
               # PyYAML and others had no wheels in 2018, and uv builds them only with setuptools
               # 40.8 or later. That came out in February 2019, so this build tool, and nothing
               # else, may be newer than the merge date.
               prepare=(
                   "mkdir -p /etc/uv && echo 'exclude-newer-package = "
                   "{ setuptools = \"2019-02-06T00:00:00Z\" }' > /etc/uv/uv.toml",
               )),
        ("apispec",),
    ),
    _RDFLIB + "/pull/2869": _rdflib("3.11.9-bookworm", "networkx", "html", "lxml", "orjson"),
    _RDFLIB + "/pull/2925": _rdflib("3.11.10-bookworm", "networkx", "lxml", "orjson"),
    _PYMONGO + "/pull/1703": _pymongo("3.12.4-bookworm"),
    _PYMONGO + "/pull/1735": _pymongo("3.12.5-bookworm"),
    _PYMONGO + "/pull/2004": _pymongo("3.12.7-bookworm"),
}

CAUSES: Dict[str, str] = {}
