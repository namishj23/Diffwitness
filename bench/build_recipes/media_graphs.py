"""yt-dlp, youtube-dl, gallery-dl, tumblr-utils, fpdf2, manim and networkx (26 PRs)."""

from __future__ import annotations

from typing import Dict

from bench.build_recipes import BuildPlan
from bench.recipes import python
from sandbox.project import Recipe

GITHUB = "https://github.com/"
_ON_PATH = {"PYTHONPATH": "/src"}
_PYTHON = {
    "2.7.17-buster": "b5a5df9a94add516cef076fe7cd4fe86035f10be257d9388fcb1fe662628e3e4",
    "3.6.15-buster": "56ba32a1c5aa030914cc957f1c9fe58d9d462bdf89a1e5f2b4dbdda68085327e",
    "3.11.4-bookworm": "d7df302a1bcf4db50650da79c174f5d8d973fa4753e0275696644c5bdb477c00",
    "3.11.5-bookworm": "844b3044eef9d990d3c640e046241ac3963cf6bf4a4cd6b831bf3e1752687698",
    "3.11.6-bookworm": "ba7a7ac30c38e119c4304f98ef0e188f90f4f67a958bb6899da9defb99bfb471",
    "3.11.7-bookworm": "1620f0640a0e4a791022396a06173be18a9476d4d705e9962240bfcdd72147d8",
    "3.12.3-bullseye": "9b7b707f0d9faab8544b815c9b4b5f73cab5a33753cf2ea99110fe4ab30e1d9c",
    "3.12.3-bookworm": "25dee7f137aa44c4962d21346385737eb81954b6f06f519fcc348b67f6483d3c",
    "3.12.8-bookworm": "68ca65265c466f4b64f8ddab669e13bcba8d4ba77ec4c26658d36f2b9d1b1cad",
    "3.12.9-bookworm": "551c386b532bd5c9a3d84809ebc7d9052771d22c9edb1ccaab0df7307b7bb9e0",
    "3.12.12-bookworm": "c0abd0758831ad99b7a29e0c1a875da9c4abb9a2e3f21e2eeb585dbcadfb6cd0",
}


def _pinned(version: str) -> str:
    return f"python:{version}@sha256:{_PYTHON[version]}"


def _networkx(image: str) -> BuildPlan:
    """NetworkX needs no package itself. Its tests use the default and the extra ones."""
    return BuildPlan(
        Recipe(GITHUB + "networkx/networkx", image,
               ("requirements/default.txt", "requirements/extra.txt", "requirements/test.txt"),
               # To compile pygraphviz, which has no wheels.
               system_packages=("graphviz", "libgraphviz-dev"),
               install=True),  # registers the backend entry points
        ("networkx",),
    )


def _yt_dlp(image: str, *extras: str) -> BuildPlan:
    """yt-dlp's own CI also installs only the packages, and tests the source folder."""
    requirements = ["pyproject.toml"]
    for extra in extras:
        requirements += ["--extra", extra]
    return BuildPlan(
        Recipe(GITHUB + "yt-dlp/yt-dlp", image, tuple(requirements), _ON_PATH,
               packages=("pytest",)),
        ("yt_dlp",),
    )


_YT_DLP = GITHUB + "yt-dlp/yt-dlp/pull/"
_NETWORKX = GITHUB + "networkx/networkx/pull/"
# "default" holds the packages yt-dlp normally runs with, or nothing where they are required ones.
_YT_DLP_EXTRAS = ("default", "test", "curl-cffi")

PLANS: Dict[str, BuildPlan] = {
    _YT_DLP + "7985": BuildPlan(
        Recipe(GITHUB + "yt-dlp/yt-dlp", _pinned("3.11.6-bookworm"), ("requirements.txt",),
               _ON_PATH, packages=("pytest",)),
        ("yt_dlp",),
    ),
    _YT_DLP + "9613": _yt_dlp(python("3.12.2-bookworm"), "dev", "curl-cffi"),
    _YT_DLP + "10149": _yt_dlp(python("3.12.4-bookworm"), *_YT_DLP_EXTRAS),
    _YT_DLP + "10248": _yt_dlp(python("3.12.4-bookworm"), *_YT_DLP_EXTRAS),
    _YT_DLP + "11250": _yt_dlp(python("3.12.7-bookworm"), *_YT_DLP_EXTRAS),
    _YT_DLP + "10649": _yt_dlp(_pinned("3.12.9-bookworm"), *_YT_DLP_EXTRAS),
    _YT_DLP + "13563": _yt_dlp(python("3.12.11-bookworm"), *_YT_DLP_EXTRAS),
    _YT_DLP + "12664": _yt_dlp(python("3.12.11-bookworm"), *_YT_DLP_EXTRAS),
    _YT_DLP + "15145": _yt_dlp(_pinned("3.12.12-bookworm"), *_YT_DLP_EXTRAS),
    GITHUB + "ytdl-org/youtube-dl/pull/9288": BuildPlan(
        # The project declares Python 2.6 to 3.5 and no packages. Python 3.5.2 was current, but it
        # has no arm64 image, and uv needs Python 3.6 or later.
        Recipe(GITHUB + "ytdl-org/youtube-dl", _pinned("3.6.15-buster"), (), _ON_PATH,
               packages=("pytest",)),
        ("youtube_dl",),
    ),
    GITHUB + "mikf/gallery-dl/pull/5824": BuildPlan(
        # Its CI installs youtube-dl and yt-dlp for the tests of the ytdl options.
        Recipe(GITHUB + "mikf/gallery-dl", python("3.12.4-bookworm"), ("requirements.txt",),
               _ON_PATH, packages=("pytest", "youtube-dl", "yt-dlp")),
        ("gallery_dl",),
    ),
    GITHUB + "bbolli/tumblr-utils/pull/209": BuildPlan(
        # Python 2 scripts without a package or requirement files: they import httplib, urllib2
        # and Queue, which Python 3 does not have.
        Recipe(GITHUB + "bbolli/tumblr-utils", _pinned("2.7.17-buster"), (), _ON_PATH,
               packages=("pytest",)),
        ("tumblr_backup",),
    ),
    GITHUB + "py-pdf/fpdf2/pull/1179": BuildPlan(
        # Bullseye: fpdf imports endesive, whose oscrypto cannot read the version number of the
        # OpenSSL in the bookworm image.
        Recipe(GITHUB + "py-pdf/fpdf2", _pinned("3.12.3-bullseye"),
               ("setup.cfg", "test/requirements.txt"), _ON_PATH,
               system_packages=("qpdf",)),  # the tests compare PDF files with it
        ("fpdf",),
    ),
    GITHUB + "ManimCommunity/manim/pull/3520": BuildPlan(
        Recipe(GITHUB + "ManimCommunity/manim", _pinned("3.11.7-bookworm"), ("pyproject.toml",),
               packages=("pytest>=7.4.3,<8",),
               system_packages=("libpango1.0-dev", "libcairo2-dev", "libgl1", "libegl1", "ffmpeg"),
               install=True,
               # -q: Manim's setup opens a display to print the report header, and there is none.
               pytest_options=("-o", "addopts=", "-q")),
        ("manim",),
    ),
    _NETWORKX + "6759": _networkx(_pinned("3.11.4-bookworm")),
    _NETWORKX + "6682": _networkx(_pinned("3.11.4-bookworm")),
    _NETWORKX + "6814": _networkx(_pinned("3.11.4-bookworm")),
    _NETWORKX + "6841": _networkx(_pinned("3.11.5-bookworm")),
    _NETWORKX + "6941": _networkx(_pinned("3.11.6-bookworm")),
    _NETWORKX + "7059": _networkx(_pinned("3.11.6-bookworm")),
    _NETWORKX + "7019": _networkx(python("3.12.1-bookworm")),
    _NETWORKX + "7338": _networkx(python("3.12.2-bookworm")),
    _NETWORKX + "7414": _networkx(_pinned("3.12.3-bookworm")),
    _NETWORKX + "7424": _networkx(_pinned("3.12.3-bookworm")),
    _NETWORKX + "7447": _networkx(python("3.12.4-bookworm")),
    _NETWORKX + "7739": _networkx(_pinned("3.12.8-bookworm")),
}

CAUSES: Dict[str, str] = {
    GITHUB + "bbolli/tumblr-utils/pull/209":
        "its scripts run only on Python 2, for which uv installs no packages, so pytest is missing",
}
