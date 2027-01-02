"""Recipes for the numeric, machine-learning and laboratory projects."""

from __future__ import annotations

from typing import Dict, Tuple

from bench.build_recipes import BuildPlan
from bench.recipes import python
from sandbox.project import Recipe

GITHUB = "https://github.com/"
_ON_PATH = {"PYTHONPATH": "/src"}

# Images that bench/recipes.py does not pin.
_PY_3_7_4 = (
    "python:3.7.4-buster"
    "@sha256:a4a5652675afc5d78c16f351fa5fc0ce581b33e1406cf753d24c41cd15da2838")
_PY_3_7_5 = (
    "python:3.7.5-buster"
    "@sha256:f2b8ab91d713a2556c217987835696fe068adf201891736fe3c4af0a100425f2")
_PY_3_8_0 = (
    "python:3.8.0-buster"
    "@sha256:149ca71b51adeb687c69b59bb81d498fc986d44141b95e63fb3c97e09ba4fe32")
_PY_3_8_12 = (
    "python:3.8.12-buster"
    "@sha256:68ec574795896e77ac5b9a5a248844d1a01d70abdac40bae1235c7d014db2db1")
_PY_3_11_8 = (
    "python:3.11.8-bullseye"
    "@sha256:49f98d464234f1bac52de86598ee55aeb13b6e4d0cbc09f919d0868fc6a47148")
_PY_3_11_11 = (
    "python:3.11.11-bookworm"
    "@sha256:4ca910a51a1a474e5d95aa52455331b2a94272eeae3c498be1ad7a2ff9b00bf3")
_PY_3_12_3 = (
    "python:3.12.3-bookworm"
    "@sha256:25dee7f137aa44c4962d21346385737eb81954b6f06f519fcc348b67f6483d3c")
_PY_3_12_12 = (
    "python:3.12.12-bookworm"
    "@sha256:c0abd0758831ad99b7a29e0c1a875da9c4abb9a2e3f21e2eeb585dbcadfb6cd0")


def _from_archive(*packages: str) -> str:
    """Install Debian packages on Debian 10 or 11, whose files have moved to Debian's archive."""
    return ("sed -i -e 's/deb.debian.org/archive.debian.org/' "
            "-e 's/security.debian.org/archive.debian.org/' /etc/apt/sources.list && "
            "apt-get -o Acquire::Check-Valid-Until=false update -qq && "
            f"apt-get install -y -qq --no-install-recommends {' '.join(packages)}")


def _sympy(image: str) -> BuildPlan:
    return BuildPlan(
        Recipe(GITHUB + "sympy/sympy", image, ("setup.py",), _ON_PATH, packages=("pytest",)),
        ("sympy",),
    )


_GRIZZLY = BuildPlan(
    Recipe(
        GITHUB + "MozillaSecurity/grizzly", python("3.11.9-bookworm"), ("setup.cfg",),
        {"SETUPTOOLS_SCM_PRETEND_VERSION": "0.0.0"},
        packages=("pytest", "pytest-mock"),  # from tox.ini
        install=True,
    ),
    ("grizzly", "loki", "sapphire"),
)


_QT_LIBRARIES = ("libgl1", "libegl1", "libxkbcommon0", "libdbus-1-3", "libfontconfig1",
                 "libglib2.0-0")


def _pymeasure(
    image: str, version: str, system_packages: Tuple[str, ...] = (), prepare: Tuple[str, ...] = ()
) -> BuildPlan:
    return BuildPlan(
        Recipe(
            GITHUB + "pymeasure/pymeasure", image,
            ("setup.cfg", "--extra", "tests", "--extra", "tcp", "--extra", "python-vxi11"),
            # No display in the container, so Qt draws to memory.
            {"SETUPTOOLS_SCM_PRETEND_VERSION": version, "QT_QPA_PLATFORM": "offscreen"},
            # The project leaves the choice of Qt to the user, and pytest-qt stops without one.
            # Of the supported bindings, only PySide6 has wheels for arm64.
            packages=("pyside6",), system_packages=system_packages, prepare=prepare, install=True,
        ),
        ("pymeasure", "pymeasure.display.windows"),
    )


def _keras(
    image: str, metadata: str, packages: Tuple[str, ...], system_packages: Tuple[str, ...] = ()
) -> BuildPlan:
    return BuildPlan(
        Recipe(
            GITHUB + "keras-team/keras", image, (metadata, "requirements-common.txt"),
            # requirements.txt itself cannot be resolved here: tensorflow-cpu has no arm64
            # wheels. These are its entries, with the tensorflow package of the same release.
            packages=(*packages, "tf_keras", "torch>=2.1.0", "torchvision>=0.16.0", "jax[cpu]",
                      "flax"),
            system_packages=system_packages,
            install=True,
        ),
        ("keras",),
    )


# krkn's requirements name this SDK by its Git address, with no version. This is the newest commit
# on the merge date. Its own requirements are wheels inside the checkout, so it needs a fixed path.
_VSPHERE = "be0a573a18e513bed5e4fb2baaca1822efebea95"
_KRKN = BuildPlan(
    Recipe(
        GITHUB + "krkn-chaos/krkn", python("3.9.13-bullseye"),
        ("requirements.txt", "--override", "/overrides.in"), _ON_PATH, packages=("pytest",),
        prepare=(
            "git init -q /vsphere && cd /vsphere && git fetch -q --depth 1 "
            f"https://github.com/vmware/vsphere-automation-sdk-python {_VSPHERE} "
            f"&& git checkout -q FETCH_HEAD && test \"$(git rev-parse HEAD)\" = {_VSPHERE}",
            "echo 'vsphere-automation-sdk @ file:///vsphere' > /overrides.in && "
            "sed -nE \"s#.*'([a-z-]+) @ file://localhost/\\{\\}/(lib/.*\\.whl)'.*"
            "#\\1 @ file:///vsphere/\\2#p\" /vsphere/setup.py >> /overrides.in && "
            "cat /overrides.in && test \"$(wc -l < /overrides.in)\" = 10",
        ),
    ),
    ("kraken", "kraken.plugins"),
)



def _scikit_learn_2019(image: str) -> BuildPlan:
    """scikit-learn before pyproject.toml, compiled in place as its own guide describes.

    No arm64 wheels of numpy, scipy or Cython existed in 2019, so those are compiled as well: once,
    and kept in uv's cache, because resolving the requirements needs them again. The project names
    no build requirements, so nothing may be built in isolation.
    """
    return BuildPlan(
        Recipe(
            GITHUB + "scikit-learn/scikit-learn", image, ("setup.py",),
            {"PYTHONPATH": "/src", "NPY_NUM_BUILD_JOBS": "4", "UV_NO_BUILD_ISOLATION": "1",
             "UV_NO_CACHE": "false", "UV_CACHE_DIR": "/opt/uv-cache"},
            packages=("pytest", "cython"),
            prepare=(
                _from_archive("gfortran", "libopenblas-dev"),
                "uv pip install -q setuptools wheel cython",
                "uv pip install -q numpy",
                "uv pip install -q scipy",
            ),
            finish=("cd /src && python setup.py build_ext --inplace -j 4",),
        ),
        ("sklearn", "sklearn.tree", "sklearn.svm"),
    )


# Some requirements of pandas and polars depend on pandas and polars, and would bring in a released
# one beside the PR's code. This uv setting keeps it out when packages are resolved and installed.
_EXCLUDES = {"UV_EXCLUDE": "/excludes.in"}
_WITHOUT_EXCLUDES = "env -u UV_EXCLUDE uv pip install -q --no-deps"

# pandas: the compiled parts are built by the project's own build system, then put next to the
# source. Its editable mode would start a compiler on import, which a read-only sandbox cannot do.
# Without a version tag, pandas calls itself version 0 and other packages refuse to work with it.
_PANDAS = BuildPlan(
    Recipe(
        GITHUB + "pandas-dev/pandas", python("3.12.11-bookworm"),
        ("pyproject.toml", "--extra", "test", "--extra", "pyarrow", "--extra", "performance",
         "--extra", "computation", "--extra", "excel", "--extra", "hdf5", "--extra", "html",
         "--extra", "xml", "--extra", "plot", "--extra", "output-formatting",
         "--extra", "compression", "--extra", "timezone", "--extra", "fss"),
        {"PYTHONPATH": "/src", **_EXCLUDES},
        prepare=("echo pandas > /excludes.in",),
        finish=(
            "cd /src && git tag v3.0.0.dev0 && "
            f"{_WITHOUT_EXCLUDES} --target /tmp/built -C compile-args=-j4 /src",
            "cd /tmp/built && find pandas '(' -name '*.so' -o -name _version_meson.py ')' "
            "-exec cp --parents '{}' /src ';' && rm -rf /tmp/built",
        ),
    ),
    ("pandas", "pandas._libs.algos"),
)

# polars: a Python package and a compiled one. pyproject.toml asks for the released compiled
# package, so the requirements come from requirements-dev.txt instead.
_RUSTUP = "https://static.rust-lang.org/rustup/archive/1.28.2/aarch64-unknown-linux-gnu/rustup-init"
_RUSTUP_SHA256 = "e3853c5a252fca15252d07cb23a1bdd9377a8c6f3efa01531109281ae47f841c"
_POLARS = BuildPlan(
    Recipe(
        GITHUB + "pola-rs/polars", _PY_3_12_12,
        ("py-polars/requirements-dev.txt",),
        # An unoptimised build without debug symbols, as in the project's own test workflow.
        {"CARGO_HOME": "/opt/cargo", "RUSTUP_HOME": "/opt/rustup", "CARGO_BUILD_JOBS": "4",
         "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_INCREMENTAL": "0", **_EXCLUDES},
        # The newest on the merge date. All of its releases up to then were withdrawn later, and uv
        # takes a withdrawn release only by its exact version.
        packages=("polars-cloud==0.4.0",),
        system_packages=("cmake",),
        prepare=(
            "echo polars > /excludes.in",
            f"curl -sSfo /tmp/rustup-init {_RUSTUP} && "
            f"echo '{_RUSTUP_SHA256}  /tmp/rustup-init' | sha256sum -c && "
            "chmod +x /tmp/rustup-init && /tmp/rustup-init -y -q --profile minimal "
            "--default-toolchain nightly-2025-10-24 && rm /tmp/rustup-init",
        ),
        finish=(
            ". /opt/cargo/env && cd /src && CARGO_TARGET_DIR=/tmp/target maturin build "
            "-m py-polars/runtime/Cargo.toml --out /tmp/built && "
            f"{_WITHOUT_EXCLUDES} /tmp/built/*.whl && "
            "rm -rf /tmp/target /tmp/built /opt/cargo/registry /opt/cargo/git",
            f"{_WITHOUT_EXCLUDES} -e /src/py-polars",
        ),
        root="/src/py-polars",
    ),
    ("polars", "_polars_runtime_64._polars_runtime_64"),
)

PLANS: Dict[str, BuildPlan] = {
    GITHUB + "sympy/sympy/pull/19548": _sympy(python("3.8.3-buster")),
    GITHUB + "sympy/sympy/pull/21626": _sympy(python("3.8.11-buster")),
    GITHUB + "sympy/sympy/pull/22286": _sympy(_PY_3_8_12),
    GITHUB + "MozillaSecurity/grizzly/pull/441": _GRIZZLY,
    GITHUB + "MozillaSecurity/grizzly/pull/443": _GRIZZLY,
    GITHUB + "OpShin/opshin/pull/404": BuildPlan(
        Recipe(
            GITHUB + "OpShin/opshin", python("3.11.9-bookworm"), ("pyproject.toml",),
            packages=("pytest>=7.3.1,<9", "hypothesis>=6.98.2,<7", "parameterized>=0.9,<0.10"),
            install=True,
        ),
        ("opshin",),
    ),
    # Debian 11, because the PySide6 of March 2024 needs its version of ICU.
    GITHUB + "pymeasure/pymeasure/pull/1043": _pymeasure(
        _PY_3_11_8, "0.13.1",
        prepare=(_from_archive(*_QT_LIBRARIES, "libicu67", "libdouble-conversion3"),)),
    GITHUB + "pymeasure/pymeasure/pull/1004": _pymeasure(
        _PY_3_12_3, "0.14.0", system_packages=_QT_LIBRARIES),
    GITHUB + "krkn-chaos/krkn/pull/292": _KRKN,
    GITHUB + "microsoft/graphrag/pull/1209": BuildPlan(
        Recipe(
            GITHUB + "microsoft/graphrag", python("3.11.10-bookworm"), ("pyproject.toml",),
            {"PYTHONPATH": "/src", "POETRY_DYNAMIC_VERSIONING_BYPASS": "0.0.0"},
            packages=("pytest>=8.3.2,<9", "pytest-asyncio>=0.24,<0.25"),
        ),
        ("graphrag",),
    ),
    GITHUB + "keras-team/keras/pull/20064": _keras(
        python("3.11.9-bookworm"), "setup.py", ("tensorflow~=2.17.0",),
        ("libhdf5-dev",)),  # h5py had no arm64 wheel of its newest release yet
    GITHUB + "keras-team/keras/pull/20736": _keras(
        _PY_3_11_11, "pyproject.toml", ("tensorflow~=2.18.0", "tf2onnx")),
    GITHUB + "scikit-learn/scikit-learn/pull/28348": BuildPlan(
        Recipe(
            GITHUB + "scikit-learn/scikit-learn", python("3.12.1-bookworm"),
            ("pyproject.toml", "--extra", "tests"), {"SKLEARN_BUILD_PARALLEL": "4"}, install=True,
        ),
        ("sklearn", "sklearn.tree", "sklearn.svm"),
    ),
    GITHUB + "scikit-learn/scikit-learn/pull/10830": _scikit_learn_2019(_PY_3_7_4),
    GITHUB + "scikit-learn/scikit-learn/pull/14702": _scikit_learn_2019(_PY_3_7_5),
    GITHUB + "scikit-learn/scikit-learn/pull/15832": _scikit_learn_2019(_PY_3_8_0),
    GITHUB + "pandas-dev/pandas/pull/61985": _PANDAS,
    GITHUB + "pola-rs/polars/pull/25016": _POLARS,
}

CAUSES: Dict[str, str] = {
    GITHUB + "microsoft/graphrag/pull/1209":
        "a required package version no longer exists: lancedb 0.13 was removed from PyPI",
}
