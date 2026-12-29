"""A Docker command-line client that carries no credentials and no host environment.

Every command runs with an empty Docker configuration (no registry logins, no proxy settings
that Docker would copy into containers) and a minimal environment. Only a local Unix socket is
accepted, so untrusted code is never sent to a remote Docker host.

The user's rule (2026-12-30): Docker may access the DiffWitness folder and nothing else on this
Mac. Everything handed to Docker is staged in .sandbox/ inside that folder, and the location
cannot be changed by callers.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from typing import Dict, Iterator, List, Mapping, Optional, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STAGING_ROOT = PROJECT_ROOT / ".sandbox"
MAX_STAGED_BYTES = 50 * 1024 * 1024
_DESKTOP = Path("/Applications/Docker.app/Contents/Resources")
_CLI_PLUGIN_DIRS = [str(_DESKTOP / "cli-plugins")]


class SandboxError(Exception):
    """The sandbox itself failed. This says nothing about the code that was to be run."""


def find_docker() -> str:
    """Locate the docker command, including where Docker Desktop puts it."""
    found = shutil.which("docker")
    if found:
        return found
    for candidate in (Path.home() / ".docker/bin/docker", _DESKTOP / "bin/docker"):
        if candidate.is_file():
            return str(candidate)
    raise SandboxError("the docker command was not found")


def _staging_root() -> Path:
    """Create the staging folder, refusing one that leads outside the project folder."""
    resolved = STAGING_ROOT.resolve()  # follows a symbolic link, if someone planted one
    if PROJECT_ROOT not in resolved.parents:
        raise SandboxError(f"Docker may only access {PROJECT_ROOT}, not {resolved}")
    resolved.mkdir(mode=0o700, exist_ok=True)
    if any(character in str(resolved) for character in ',"\n'):
        raise SandboxError(f"staging folder path has characters Docker cannot mount: {resolved}")
    return resolved


@contextlib.contextmanager
def staged_files(files: Mapping[str, bytes]) -> Iterator[Path]:
    """Write files to a new private folder, yield it, then delete it.

    Callers pass file contents, never host paths. That is what makes it impossible to hand the
    home folder, the Docker socket or a login to a container by mistake.
    """
    if sum(len(content) for content in files.values()) > MAX_STAGED_BYTES:
        raise SandboxError(f"staged files exceed {MAX_STAGED_BYTES} bytes")
    with tempfile.TemporaryDirectory(dir=_staging_root(), prefix="run-") as name:
        folder = Path(name) / "files"
        folder.mkdir()
        for relative, content in files.items():
            path = PurePosixPath(relative)
            if not relative or path.is_absolute() or ".." in path.parts or "\0" in relative:
                raise SandboxError(f"unsafe file name: {relative!r}")
            target = folder.joinpath(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            target.chmod(0o644)
        for directory in [folder, *(p for p in folder.rglob("*") if p.is_dir())]:
            directory.chmod(0o755)  # readable by the container's unprivileged user
        yield folder


class DockerClient:
    """Runs docker commands for one sandbox operation. Use as a context manager."""

    def __init__(self, docker: Optional[str] = None) -> None:
        self.docker = docker or find_docker()
        self._config: Optional[tempfile.TemporaryDirectory] = None
        self._host = ""

    def __enter__(self) -> DockerClient:
        self._host = self._local_endpoint()
        self._config = tempfile.TemporaryDirectory(dir=_staging_root(), prefix="cfg-")
        settings = {"cliPluginsExtraDirs": _CLI_PLUGIN_DIRS}
        Path(self._config.name, "config.json").write_text(json.dumps(settings), "utf-8")
        return self

    def __exit__(self, *_: object) -> None:
        if self._config is not None:
            self._config.cleanup()
            self._config = None

    def _local_endpoint(self) -> str:
        host = os.environ.get("DOCKER_HOST", "")
        if not host:
            # The only command that uses the user's own configuration: it finds the socket.
            command = [self.docker, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]
            try:
                done = subprocess.run(
                    command, capture_output=True, text=True, timeout=30, check=False
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                raise SandboxError(f"could not find the Docker endpoint: {error}") from error
            host = done.stdout.strip()
        if not host.startswith("unix://"):
            raise SandboxError(f"only a local Docker socket is allowed, found {host or 'none'!r}")
        return host

    @property
    def environment(self) -> Dict[str, str]:
        if self._config is None:
            raise SandboxError("DockerClient must be used as a context manager")
        return {
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": self._config.name,
            "DOCKER_CONFIG": self._config.name,
            "DOCKER_HOST": self._host,
        }

    def command(self, args: Sequence[str]) -> List[str]:
        return [self.docker, *args]

    def run(
        self, *args: str, timeout: float = 60, check: bool = True
    ) -> subprocess.CompletedProcess:
        """Run a docker command and capture its output. Raises SandboxError on failure."""
        try:
            done = subprocess.run(
                self.command(args), env=self.environment, stdin=subprocess.DEVNULL,
                capture_output=True, timeout=timeout, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise SandboxError(f"docker {args[0]} did not finish: {error}") from error
        if check and done.returncode != 0:
            detail = done.stderr.decode("utf-8", "replace").strip()[-2000:]
            raise SandboxError(f"docker {args[0]} failed: {detail or 'no error output'}")
        return done
