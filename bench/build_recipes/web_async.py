"""Build recipes for web frameworks, async libraries, task queues and chat bots."""

from __future__ import annotations

from typing import Any, Dict

from bench.build_recipes import BuildPlan
from bench.recipes import GITHUB, python
from sandbox.project import Recipe

_PYTHON = {
    "3.6.2-stretch": "41a2fdb3b69ef66ca74a597479a5b6dee643580f307885ecadcfbb4584887663",
    "3.9.2-buster": "56f1b4dbdebb3b6ec31126e256c0852d18e79909ed1df8b594e562ab31f9e562",
    "3.9.5-buster": "bb738a13e61033430204bc70344a87f4db911c024bb5374d71dd94646ac46d67",
    "3.10.7-bullseye": "234b63accb43e9af2fc01f3916e7950974aba9254898bc2081e5d295de657b7d",
    "3.10.10-bullseye": "44c9f73a82a6d95d85d4b768611ceb2c726fd501b8876447819e402295c66755",
    "3.10.11-bullseye": "992065d5cb20c67ab2def49821c1ec8ef7d816d53966d27471a4eccef9d4564e",
    "3.11.4-bookworm": "d7df302a1bcf4db50650da79c174f5d8d973fa4753e0275696644c5bdb477c00",
    "3.12.6-bookworm": "78409b7acdc408ff1dbdc936e246edcb07bba423581db47399f7db3ecad68852",
    "3.13.1-bookworm": "331d6556baf032897f36a9ef4b52688d7f4809d14927dab9fb2400651e4aaa89",
}


def _python(version: str) -> str:
    return f"python:{version}@sha256:{_PYTHON[version]}"


_ON_PATH = {"PYTHONPATH": "/src"}

# Uvicorn asks for h11's master branch. This is its commit on both merge dates.
_H11 = "h11 @ git+https://github.com/python-hyper/h11.git@a2c68948accadc3876dffcf979d98002e4a4ed27"
_UVICORN: Dict[str, Any] = dict(requirements=("pyproject.toml", "--extra", "standard"),
                                install=True)

# Part of what Celery's CI installs for its unit tests: the extras that are cheap to install. CI
# also takes kombu's master branch, which is newer than the merge dates, so kombu comes from PyPI.
_CELERY_EXTRAS = tuple(
    f"requirements/extras/{name}.txt" for name in (
        "redis", "sqlalchemy", "pymemcache", "auth", "tblib", "eventlet", "gevent",
        "elasticsearch", "azureblockblob"))
_CELERY_2023 = BuildPlan(
    Recipe(GITHUB + "celery/celery", _python("3.10.10-bullseye"),
           ("requirements/default.txt", "requirements/test.txt", *_CELERY_EXTRAS), install=True),
    ("celery",),
)

_KOMBU_EXTRAS = tuple(
    f"requirements/extras/{name}.txt" for name in (
        "redis", "mongodb", "yaml", "msgpack", "azureservicebus", "azurestoragequeues", "sqs",
        "consul", "zookeeper", "brotli", "zstd", "sqlalchemy"))

_FASTAPI: Dict[str, Any] = dict(
    # The test requirements also list FastAPI itself, which is installed from each version.
    requirements=("requirements-tests.txt", "--no-emit-package", "fastapi"), install=True)

_TORTOISE = BuildPlan(
    Recipe(GITHUB + "tortoise/tortoise-orm", python("3.12.7-bookworm"),
           ("pyproject.toml", "--extra", "asyncpg", "--extra", "aiomysql", "--extra", "psycopg"),
           # As in bench/recipes.py: the default test database is in the read-only source folder.
           {"TORTOISE_TEST_DB": "sqlite:///tmp/test.sqlite3"},
           packages=("pytest", "pytest-asyncio>=0.24,<0.25", "pydantic>=2,!=2.7.0"),
           install=True),
    ("tortoise",),
)

# Hangoutsbot installs these from their default branches. Local copies hold each branch at its
# last commit before the merge date, and git is told to read the copies instead.
_HANGOUTSBOT_GIT = {
    "hangoutsbot/hangups.git": "287b5e56181139f700d5de082de2773212204856",
    "loisaidasam/pyslack.git": "bce0dcbe830b95ba548b58c7ceea07923589a8ec",
    "carpedm20/emoji": "8a8654f44b0844ac93ed444fffab7ee3e9dcc8ec",
}

PLANS: Dict[str, BuildPlan] = {
    GITHUB + "Kludex/starlette/pull/2815": BuildPlan(
        Recipe(GITHUB + "Kludex/starlette", _python("3.13.1-bookworm"),
               ("pyproject.toml", "--extra", "full"),
               packages=("pytest==8.3.4", "trio==0.27.0", "importlib-metadata==8.5.0",
                         "typing_extensions==4.12.2"),
               install=True),
        ("starlette", "starlette.testclient"),
    ),
    GITHUB + "Kludex/uvicorn/pull/1916": BuildPlan(
        Recipe(GITHUB + "Kludex/uvicorn", python("3.12.1-bookworm"), **_UVICORN,
               packages=(_H11, "a2wsgi==1.8.0", "wsproto==1.2.0", "websockets==12.0",
                         "pytest==7.4.3", "pytest-mock==3.11.1", "trustme==1.1.0",
                         "cryptography==41.0.6", "httpx==0.25.2", "watchgod==0.8.2")),
        ("uvicorn",),
    ),
    GITHUB + "Kludex/uvicorn/pull/2243": BuildPlan(
        Recipe(GITHUB + "Kludex/uvicorn", python("3.12.2-bookworm"), **_UVICORN,
               packages=(_H11, "a2wsgi==1.10.0", "wsproto==1.2.0", "websockets==12.0",
                         "pytest==8.0.0", "pytest-mock==3.12.0", "trustme==1.1.0",
                         "cryptography==42.0.2", "httpx==0.26.0", "watchgod==0.8.2")),
        ("uvicorn",),
    ),
    GITHUB + "agronholm/anyio/pull/779": BuildPlan(
        Recipe(GITHUB + "agronholm/anyio", _python("3.12.6-bookworm"),
               ("pyproject.toml", "--extra", "test"),
               {"SETUPTOOLS_SCM_PRETEND_VERSION": "4.4.0"}, install=True),
        ("anyio", "anyio.pytest_plugin"),
    ),
    GITHUB + "aio-libs/aiohttp/pull/5498": BuildPlan(
        # The setuptools of that date cannot do an editable install, so the C parts are built in
        # place, with the steps of the project's Makefile.
        Recipe(GITHUB + "aio-libs/aiohttp", _python("3.9.2-buster"),
               ("requirements/test.txt", "requirements/cython.txt"), _ON_PATH,
               finish=(
                   # GitHub no longer serves the git:// address in .gitmodules.
                   "cd /src && git -c url.https://github.com/.insteadOf=git://github.com/ "
                   "submodule update -q --init",
                   "cd /src && python tools/gen.py && for source in aiohttp/*.pyx; do "
                   "cython -3 \"$source\" -I aiohttp || exit 1; done",
                   "cd /src && python setup.py -q build_ext --inplace",
               )),
        ("aiohttp", "aiohttp._helpers", "aiohttp._http_parser", "aiohttp._http_writer",
         "aiohttp._websocket"),
    ),
    GITHUB + "aio-libs/yarl/pull/954": BuildPlan(
        # Without line tracing, as in the released wheels. An editable install turns it on.
        Recipe(GITHUB + "aio-libs/yarl", _python("3.12.6-bookworm"), ("requirements/test.txt",),
               {"YARL_CYTHON_TRACING": "0"}, install=True),
        ("yarl", "yarl._quoting_c", "yarl._helpers_c"),
    ),
    GITHUB + "celery/celery/pull/8058": _CELERY_2023,
    GITHUB + "celery/celery/pull/8064": _CELERY_2023,
    GITHUB + "celery/celery/pull/9430": BuildPlan(
        Recipe(GITHUB + "celery/celery", python("3.12.7-bookworm"),
               ("requirements/default.txt", "requirements/test.txt", *_CELERY_EXTRAS),
               install=True),
        ("celery",),
    ),
    GITHUB + "celery/kombu/pull/1595": BuildPlan(
        Recipe(GITHUB + "celery/kombu", _python("3.10.7-bullseye"),
               ("requirements/default.txt", *_KOMBU_EXTRAS),
               # requirements/test.txt by hand: uv cannot read its "pytz>dev".
               packages=("pytz", "pytest~=7.1.1", "pytest-sugar", "Pyro4", "hypothesis",
                         "pytest-freezegun"),
               # azure-servicebus needs uamqp, which has no arm64 wheel and is built with cmake.
               prepare=("mkdir -p /etc/uv && echo 'extra-build-dependencies = "
                        "{ uamqp = [\"cmake\"] }' > /etc/uv/uv.toml",),
               install=True),
        ("kombu",),
    ),
    GITHUB + "celery/kombu/pull/1694": BuildPlan(
        Recipe(GITHUB + "celery/kombu", _python("3.10.11-bullseye"),
               ("requirements/default.txt", "requirements/test.txt", *_KOMBU_EXTRAS),
               install=True),
        ("kombu",),
    ),
    GITHUB + "fastapi-users/fastapi-users/pull/636": BuildPlan(
        # On the path, not installed: the flit of that date cannot do an editable install.
        Recipe(GITHUB + "fastapi-users/fastapi-users", _python("3.9.5-buster"),
               ("requirements.txt",), _ON_PATH,
               packages=("pytest", "pytest-asyncio", "pytest-mock", "asynctest", "requests",
                         "httpx", "httpx-oauth>=0.3,<0.4", "asgi_lifespan")),
        ("fastapi_users",),
    ),
    GITHUB + "fastapi/fastapi/pull/10895": BuildPlan(
        Recipe(GITHUB + "fastapi/fastapi", python("3.12.7-bookworm"), **_FASTAPI),
        ("fastapi", "fastapi.testclient"),
    ),
    GITHUB + "fastapi/fastapi/pull/11867": BuildPlan(
        Recipe(GITHUB + "fastapi/fastapi", python("3.12.5-bookworm"), **_FASTAPI),
        ("fastapi", "fastapi.testclient"),
    ),
    GITHUB + "hangoutsbot/hangoutsbot/pull/776": BuildPlan(
        # The project asks for Python 3.4.2, and uv needs 3.6. Python 3.6.1 was current on the
        # merge date, but 3.6.2 is the first release with an arm64 image.
        Recipe(GITHUB + "hangoutsbot/hangoutsbot", _python("3.6.2-stretch"),
               ("requirements.txt",),
               {"PYTHONPATH": "/src/hangupsbot", "UV_NO_GITHUB_FAST_PATH": "1",
                "UV_OVERRIDE": "/overrides.txt"},
               # uv allows this development release only when it is asked for directly.
               packages=("pytest", "setuptools==35.0.1", "hangups-urwid==1.2.2.dev0"),
               prepare=(
                   "git config --system uploadpack.allowTipSHA1InWant true",
                   *(f"git clone -q --bare {GITHUB}{name} /mirrors/{name} && "
                     f"git -C /mirrors/{name} update-ref HEAD {commit} && "
                     f"git config --system url./mirrors/{name}.insteadOf {GITHUB}{name}"
                     for name, commit in _HANGOUTSBOT_GIT.items()),
                   # hangups pins aiohttp 0.15.1. The pip of that date kept the bot's own line.
                   "echo 'aiohttp>=1.0,<1.1' > /overrides.txt",
                   # uv builds old packages with setuptools 40.8 or later (February 2019). Only
                   # this build tool may be newer than the merge date: 35.0.1 gets installed.
                   "mkdir -p /etc/uv && echo 'exclude-newer-package = { setuptools = "
                   "\"2019-02-06T00:00:00Z\" }' > /etc/uv/uv.toml",
               ),
               finish=("cd /src && git submodule update -q --init",)),
        ("hangupsbot",),
    ),
    GITHUB + "python-telegram-bot/python-telegram-bot/pull/4462": BuildPlan(
        Recipe(GITHUB + "python-telegram-bot/python-telegram-bot", _python("3.13.1-bookworm"),
               # Lists the project itself too, which is installed from each version.
               ("requirements-dev-all.txt", "--no-emit-package", "python-telegram-bot"),
               install=True),
        ("telegram", "telegram.ext"),
    ),
    GITHUB + "reflex-dev/reflex/pull/4322": BuildPlan(
        Recipe(GITHUB + "reflex-dev/reflex", python("3.12.7-bookworm"), ("pyproject.toml",),
               packages=("pytest>=7.1.2,<9", "pytest-mock>=3.10.0,<4", "pytest-asyncio>=0.24.0",
                         "pytest-benchmark>=4.0.0,<6", "dill>=0.3.8", "toml>=0.10.2,<1",
                         "pandas>=2.1.1,<3", "pillow>=10.0.0,<12", "plotly>=5.13.0,<6"),
               install=True),
        ("reflex",),
    ),
    GITHUB + "scrapy/scrapy/pull/5971": BuildPlan(
        Recipe(GITHUB + "scrapy/scrapy", _python("3.11.4-bookworm"),
               ("setup.py", "tests/requirements.txt", "-c", "tests/upper-constraints.txt"),
               # From the project's "extra-deps" test environment.
               packages=("boto3", "google-cloud-storage", "robotexclusionrulesparser", "Pillow",
                         "Twisted[http2]"),
               install=True),
        ("scrapy",),
    ),
    GITHUB + "tortoise/tortoise-orm/pull/1765": _TORTOISE,
    GITHUB + "tortoise/tortoise-orm/pull/1779": _TORTOISE,
}

CAUSES: Dict[str, str] = {}
