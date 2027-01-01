"""Recipes for Dask, Distributed, fsspec, xarray, udata and the Elastic APM agent."""

from __future__ import annotations

from typing import Dict, Tuple

from bench.build_recipes import BuildPlan
from bench.recipes import python
from sandbox.project import Recipe

GITHUB = "https://github.com/"
_ON_PATH = {"PYTHONPATH": "/src"}

# Images that bench/recipes.py does not pin.
_PYTHON = {
    "3.7.8-buster": "2d6d6647fb2bf6221357f426332d02185e45134d24e9acb38811484aab2220aa",
    "3.9.11-bullseye": "cf839089496f13ab2d1ff0fe20d18ef8238442887f2a1098689cc6ca372ed611",
    "3.9.18-bullseye": "20b998afbc8c6bcf586582aac4cde6aaaefa812b2c53369c24ba089ff4a76743",
    "3.10.4-bullseye": "86862fd2ad17902cc3a95b7effd257dfd043151f05d280170bdd6ff34f7bc78b",
    "3.10.6-bullseye": "3544b58882a63ce7c2ddbc1165c5fcd8b2b86e216aa4e835ed7eb78cbc3eba59",
    "3.10.7-bullseye": "234b63accb43e9af2fc01f3916e7950974aba9254898bc2081e5d295de657b7d",
    "3.11.5-bookworm": "844b3044eef9d990d3c640e046241ac3963cf6bf4a4cd6b831bf3e1752687698",
    "3.11.6-bookworm": "ba7a7ac30c38e119c4304f98ef0e188f90f4f67a958bb6899da9defb99bfb471",
    "3.11.7-bookworm": "1620f0640a0e4a791022396a06173be18a9476d4d705e9962240bfcdd72147d8",
    "3.12.3-bookworm": "25dee7f137aa44c4962d21346385737eb81954b6f06f519fcc348b67f6483d3c",
    "3.12.6-bookworm": "78409b7acdc408ff1dbdc936e246edcb07bba423581db47399f7db3ecad68852",
    "3.12.8-bookworm": "68ca65265c466f4b64f8ddab669e13bcba8d4ba77ec4c26658d36f2b9d1b1cad",
    "3.12.9-bookworm": "551c386b532bd5c9a3d84809ebc7d9052771d22c9edb1ccaab0df7307b7bb9e0",
}


def _image(version: str) -> str:
    return f"python:{version}@sha256:{_PYTHON[version]}"


_EDITABLE = "uv pip install -q --no-deps -e /src"
# For setuptools before 64 (August 2022), which cannot make the editable installs uv asks for.
_DEVELOP = "cd /src && python setup.py -q develop --no-deps"


def _install_as(tag: str, install: str = _EDITABLE) -> Tuple[str, ...]:
    """Tag the source with the latest release before the PR, then install it.

    These projects take their version from git tags, which the shallow fetch does not have.
    Versioneer has no environment variable for it, and asks git again on every import, when the
    sandbox user does not own the folder. Without this the version would be "0+unknown".
    """
    return (f"git -C /src tag {tag}", "git config --system --add safe.directory /src", install)


def _dask(image: str, requirements: str, release: str) -> BuildPlan:
    return BuildPlan(
        Recipe(
            GITHUB + "dask/dask", image,
            (requirements, "--extra", "complete", "--extra", "test"),
            packages=("pytest", "pytest-timeout", "scipy"), finish=_install_as(release),
        ),
        ("dask", "dask.array", "dask.dataframe"),
    )


# From continuous_integration/environment-*.yaml; the project declares no test extra. The pytest
# settings need pytest-timeout.
_DISTRIBUTED_TESTS = (
    "pytest", "pytest-cov", "pytest-repeat", "pytest-rerunfailures", "pytest-timeout",
    "asyncssh", "bokeh", "ipykernel", "ipywidgets", "lz4", "paramiko", "prometheus_client",
    "requests", "scipy", "sortedcollections", "zstandard",
)


def _distributed(
    image: str, requirements: str, release: str, install: str = _EDITABLE
) -> BuildPlan:
    """Distributed with the Dask release it requires, which has the same version number.

    The project's own CI used Dask's main branch. Every Dask release below was published before
    the merge date and has every name that both versions import from Dask, so no Dask commit is
    pinned.
    """
    return BuildPlan(
        Recipe(
            GITHUB + "dask/distributed", image, (requirements,),
            packages=(f"dask[array,dataframe]=={release}", "pyarrow", *_DISTRIBUTED_TESTS),
            finish=_install_as(release, install),
        ),
        ("distributed",),
    )


# The parts of the project's test environment (tox.ini, ci/environment-py38.yml) that install
# without a system library.
_FSSPEC_TESTS = (
    "pytest", "pytest-asyncio!=0.22.0", "pytest-benchmark", "pytest-cov", "pytest-mock",
    "cloudpickle", "dask", "distributed", "fastparquet", "jinja2", "lz4", "msgpack", "numpy",
    "pandas", "pyftpdlib", "zarr", "zstandard",
)


def _fsspec(
    image: str, requirements: str, release: str, extras: Tuple[str, ...], *packages: str
) -> BuildPlan:
    options = [x for name in extras for x in ("--extra", name)]
    return BuildPlan(
        Recipe(
            GITHUB + "fsspec/filesystem_spec", image, (requirements, *options),
            packages=(*_FSSPEC_TESTS, *packages), finish=_install_as(release),
        ),
        ("fsspec",),
    )


_FSSPEC_EXTRAS = ("arrow", "github", "http", "sftp", "smb", "tqdm")


def _xarray(image: str, release: str, extras: Tuple[str, ...], *packages: str) -> BuildPlan:
    options = [x for name in extras for x in ("--extra", name)]
    return BuildPlan(
        Recipe(
            GITHUB + "pydata/xarray", image, ("pyproject.toml", *options),
            # The test tools of the "dev" extra, which cannot be used itself: it also asks for
            # everything else.
            packages=("hypothesis", "pytest", "pytest-cov", "pytest-env", "pytest-timeout",
                      "pytest-xdist", *packages),
            finish=_install_as(release),
        ),
        ("xarray",),
    )


_XARRAY_EXTRAS = ("accel", "io", "parallel", "viz")

PLANS: Dict[str, BuildPlan] = {
    GITHUB + "dask/dask/pull/11736": _dask(
        _image("3.12.9-bookworm"), "pyproject.toml", "2025.3.0"),
    GITHUB + "dask/dask/pull/9302": _dask(_image("3.10.6-bullseye"), "setup.py", "2022.8.0"),
    GITHUB + "dask/distributed/pull/6016": _distributed(
        _image("3.10.4-bullseye"), "requirements.txt", "2022.5.0", _DEVELOP),
    GITHUB + "dask/distributed/pull/6975": _distributed(
        _image("3.10.6-bullseye"), "requirements.txt", "2022.8.1"),
    # Python 3.10.7 came out on the merge date itself.
    GITHUB + "dask/distributed/pull/7007": _distributed(
        _image("3.10.6-bullseye"), "requirements.txt", "2022.9.0"),
    GITHUB + "dask/distributed/pull/7075": _distributed(
        _image("3.10.7-bullseye"), "requirements.txt", "2022.9.2"),
    GITHUB + "dask/distributed/pull/8511": _distributed(
        python("3.12.2-bookworm"), "pyproject.toml", "2024.2.1"),
    GITHUB + "dask/distributed/pull/8793": _distributed(
        python("3.12.5-bookworm"), "pyproject.toml", "2024.8.0"),
    GITHUB + "dask/distributed/pull/8810": _distributed(
        python("3.12.4-bookworm"), "pyproject.toml", "2024.7.1"),
    GITHUB + "dask/distributed/pull/8823": _distributed(
        python("3.12.5-bookworm"), "pyproject.toml", "2024.8.1"),
    GITHUB + "dask/distributed/pull/8968": _distributed(
        _image("3.12.8-bookworm"), "pyproject.toml", "2024.12.1"),
    GITHUB + "elastic/apm-agent-python/pull/1938": BuildPlan(
        # Not the newest declared Python: the test requirements include asynctest, which cannot be
        # imported from Python 3.11 on.
        Recipe(GITHUB + "elastic/apm-agent-python", python("3.10.13-bookworm"),
               ("tests/requirements/reqs-base.txt",), install=True),
        ("elasticapm",),
    ),
    GITHUB + "fsspec/filesystem_spec/pull/1047": _fsspec(
        _image("3.10.7-bullseye"), "setup.py", "2022.8.2", _FSSPEC_EXTRAS, "pytest-vcr"),
    GITHUB + "fsspec/filesystem_spec/pull/1377": _fsspec(
        _image("3.11.5-bookworm"), "setup.py", "2023.9.2", _FSSPEC_EXTRAS, "pytest-vcr"),
    GITHUB + "fsspec/filesystem_spec/pull/1436": _fsspec(
        _image("3.11.6-bookworm"), "setup.py", "2023.10.0", _FSSPEC_EXTRAS, "pytest-vcr"),
    GITHUB + "fsspec/filesystem_spec/pull/1576": _fsspec(
        _image("3.12.3-bookworm"), "pyproject.toml", "2024.3.1", (*_FSSPEC_EXTRAS, "test")),
    GITHUB + "fsspec/filesystem_spec/pull/1631": _fsspec(
        _image("3.12.6-bookworm"), "pyproject.toml", "2024.9.0", (*_FSSPEC_EXTRAS, "test")),
    GITHUB + "opendatateam/udata/pull/2913": BuildPlan(
        # uv cannot read Celery 4.3.0's own requirement "pytz (>dev)", so it is told Celery's four
        # requirements here, with any pytz allowed. The project pins every version itself.
        Recipe(GITHUB + "opendatateam/udata", _image("3.9.18-bullseye"),
               ("requirements/test.pip",), {"UV_CONFIG_FILE": "/uv.toml"},
               prepare=(
                   "echo 'dependency-metadata = [{ name = \"celery\", version = \"4.3.0\", "
                   "requires-dist = [\"pytz\", \"billiard>=3.6.0,<4.0\", \"kombu>=4.4.0,<5.0\", "
                   "\"vine>=1.3.0\"] }]' > /uv.toml",
               ),
               install=True),
        ("udata", "udata.app"),
    ),
    GITHUB + "pydata/xarray/pull/3936": BuildPlan(
        # Not installed: xarray then calls itself version 999, as its code intends for a copy that
        # is not installed. pandas and bottleneck had no arm64 wheels in 2020 and are built from
        # source. SciPy, netCDF4, Matplotlib and numba had none either and are left out.
        Recipe(GITHUB + "pydata/xarray", _image("3.7.8-buster"), ("requirements.txt",), _ON_PATH,
               packages=("pytest", "pytest-env", "bottleneck", "cftime", "dask[array]", "pint")),
        ("xarray",),
    ),
    GITHUB + "pydata/xarray/pull/6389": BuildPlan(
        # Not installed, for the same reason. The "io" extra is replaced by the parts that have
        # arm64 wheels: rasterio needs GDAL. The lower limit on numba stops uv from taking the
        # newest NumPy and then an old numba that does not know it and has no wheel.
        Recipe(GITHUB + "pydata/xarray", _image("3.9.11-bullseye"),
               ("setup.cfg", "--extra", "accel", "--extra", "parallel", "--extra", "viz"),
               _ON_PATH,
               packages=("pytest", "pytest-cov", "pytest-env", "pytest-xdist", "cftime", "fsspec",
                         "h5netcdf", "h5py", "netCDF4", "numba>=0.55", "pint", "pooch", "sparse",
                         "zarr")),
        ("xarray",),
    ),
    GITHUB + "pydata/xarray/pull/8575": _xarray(
        _image("3.11.7-bookworm"), "v2024.01.1", _XARRAY_EXTRAS, "pint>=0.22", "sparse"),
    GITHUB + "pydata/xarray/pull/9369": _xarray(
        python("3.12.7-bookworm"), "v2024.09.0", (*_XARRAY_EXTRAS, "etc"), "array-api-strict"),
    GITHUB + "pydata/xarray/pull/9530": _xarray(
        _image("3.12.6-bookworm"), "v2024.09.0", _XARRAY_EXTRAS, "array-api-strict",
        # As the project itself declares a week later (PR 9369), so that uv picks a recent one.
        "numba>=0.54", "sparse"),
}

CAUSES: Dict[str, str] = {}
