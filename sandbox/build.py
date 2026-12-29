"""Build sandbox images: the only step with network access, and it holds no secrets.

Installing packages runs strangers' code, so it happens here, inside the build, and never on
the host. The build context is made of file contents the caller passes, so nothing else from
the host can enter it. No secret, SSH agent or build argument is ever forwarded.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping, Optional

from sandbox.client import DockerClient, SandboxError, staged_files

BASE_DOCKERFILE = Path(__file__).resolve().parent / "images" / "python312.Dockerfile"
BASE_TAG = "diffwitness-sandbox-base:py312"
_TAG = re.compile(r"^diffwitness-[a-z0-9][a-z0-9._-]*:[A-Za-z0-9][A-Za-z0-9._-]*$")


def build_image(
    files: Mapping[str, bytes],
    tag: str,
    timeout: float = 1800,
    docker: Optional[str] = None,
    no_cache: bool = False,
) -> str:
    """Build an image from files (which must include a Dockerfile) and return its ID.

    no_cache rebuilds every step, so that a measured build time is a real one.
    """
    if _TAG.match(tag) is None:
        raise SandboxError(f"image tags must look like diffwitness-<name>:<version>, got {tag!r}")
    if "Dockerfile" not in files:
        raise SandboxError("the build context has no Dockerfile")
    with DockerClient(docker) as client, staged_files(files) as context:
        options = ["--no-cache"] if no_cache else []
        client.run("build", "--network", "default", "--provenance=false", "--tag", tag,
                   *options, str(context), timeout=timeout)
        done = client.run("image", "inspect", "--format", "{{.Id}}", tag)
    return done.stdout.decode("ascii").strip()


def build_base_image(docker: Optional[str] = None) -> str:
    """Build the pinned Python 3.12 image used by the sandbox tests."""
    return build_image({"Dockerfile": BASE_DOCKERFILE.read_bytes()}, BASE_TAG, docker=docker)
