"""Run one command in a locked-down container and report what happened.

The container has no network, no secrets, a non-root user, a read-only file system with /tmp
as the only writable place, and limits on CPU, memory, processes, output and time
(Roadmap v2 p.3). The result describes the run only. Deciding what it means for a pull
request belongs to the user's HAND verdict rules (milestone 1, session 6).
"""

from __future__ import annotations

import enum
import json
import math
import os
import selectors
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from sandbox.client import DockerClient, SandboxError, staged_files

SANDBOX_USER = "65532:65532"
SANDBOX_LABEL = "diffwitness.sandbox=1"
WORK_DIRECTORY = "/work"
_MIB = 1024 * 1024


class Outcome(enum.Enum):
    """How a run ended. EXITED covers every exit code, including failures."""

    EXITED = "exited"
    TIMEOUT = "timeout"
    OUTPUT_LIMIT = "output_limit"
    OUT_OF_MEMORY = "out_of_memory"


@dataclass(frozen=True)
class Limits:
    """Resource limits for one run. Every limit is always enforced; none can be switched off."""

    seconds: float = 60.0
    memory_mib: int = 1024
    cpus: float = 1.0
    processes: int = 128
    output_bytes: int = _MIB
    tmp_mib: int = 256
    open_files: int = 1024

    def __post_init__(self) -> None:
        ceilings = {
            "seconds": (0.1, 3600), "memory_mib": (16, 16384), "cpus": (0.1, 16),
            "processes": (1, 4096), "output_bytes": (1, 64 * _MIB), "tmp_mib": (1, 8192),
            "open_files": (16, 65536),
        }
        for name, (low, high) in ceilings.items():
            value = getattr(self, name)
            if not low <= value <= high:  # also rejects NaN and infinity
                raise ValueError(f"{name} must be between {low} and {high}, got {value}")


@dataclass(frozen=True)
class SandboxResult:
    """What one run did. exit_code is None when the sandbox stopped the run."""

    outcome: Outcome
    exit_code: Optional[int]
    stdout: bytes
    stderr: bytes
    seconds: float


def create_arguments(
    name: str, image_id: str, command: Sequence[str], work: Path, limits: Limits
) -> List[str]:
    """The docker create command line. All isolation settings are here, in one place."""
    memory = f"{limits.memory_mib}m"
    # A backstop inside the kernel: if this process dies, a busy loop still ends.
    cpu_seconds = math.ceil(limits.seconds * max(limits.cpus, 1.0)) + 5
    return [
        "create", "--name", name, "--label", SANDBOX_LABEL, "--pull", "never",
        # Isolation
        "--network", "none",
        "--user", SANDBOX_USER,
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--read-only",
        "--tmpfs", f"/tmp:rw,nosuid,nodev,size={limits.tmp_mib}m,mode=1777",
        # Docker leaves /dev/shm and /dev/mqueue writable even with --read-only.
        "--ipc", "none",
        "--tmpfs", "/dev/mqueue:ro,nosuid,nodev,noexec,size=4k",
        "--mount", f"type=bind,src={work},dst={WORK_DIRECTORY},readonly",
        "--workdir", WORK_DIRECTORY,
        # Limits
        "--memory", memory, "--memory-swap", memory,
        "--cpus", str(limits.cpus),
        "--pids-limit", str(limits.processes),
        "--ulimit", f"cpu={cpu_seconds}:{cpu_seconds}",
        "--ulimit", "core=0:0",
        "--ulimit", f"nofile={limits.open_files}:{limits.open_files}",
        "--log-driver", "none",  # otherwise flooded output would fill the disk
        # Behaviour
        "--init", "--no-healthcheck", "--hostname", "sandbox",
        "--env", "HOME=/tmp", "--env", "TMPDIR=/tmp", "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--entrypoint", command[0], image_id, *command[1:],
    ]


def _image_id(client: DockerClient, image: str) -> str:
    if not image or image.startswith("-"):
        raise SandboxError(f"not an image name: {image!r}")
    done = client.run("image", "inspect", image)
    details = json.loads(done.stdout)[0]
    if (details.get("Config") or {}).get("Volumes"):
        # Docker would create a writable volume for each, outside the size limits.
        raise SandboxError(f"image {image} declares volumes, which would be writable")
    return str(details["Id"])


def _collect(
    process: subprocess.Popen, deadline: float, limit: int
) -> Tuple[Optional[Outcome], bytes, bytes]:
    """Read output until the run ends, the deadline passes or the output limit is reached."""
    assert process.stdout is not None and process.stderr is not None
    captured: Dict[int, bytearray] = {}
    remaining = limit
    stopped: Optional[Outcome] = None
    out, err = process.stdout.fileno(), process.stderr.fileno()
    with selectors.DefaultSelector() as selector:
        for descriptor in (out, err):
            captured[descriptor] = bytearray()
            selector.register(descriptor, selectors.EVENT_READ)
        while selector.get_map() and stopped is None:
            wait = deadline - time.monotonic()
            if wait <= 0:
                stopped = Outcome.TIMEOUT
                break
            for key, _ in selector.select(wait):
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    selector.unregister(key.fd)
                    continue
                captured[key.fd] += chunk[:remaining]
                if len(chunk) > remaining:
                    stopped = Outcome.OUTPUT_LIMIT
                    break
                remaining -= len(chunk)
    if stopped is None:
        try:
            process.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            stopped = Outcome.TIMEOUT
    return stopped, bytes(captured[out]), bytes(captured[err])


def _start_and_wait(client: DockerClient, name: str, limits: Limits) -> SandboxResult:
    started = time.monotonic()
    try:
        process = subprocess.Popen(
            client.command(["start", "--attach", name]), env=client.environment,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except OSError as error:
        raise SandboxError(f"could not start docker: {error}") from error
    with process:
        try:
            stopped, stdout, stderr = _collect(
                process, started + limits.seconds, limits.output_bytes
            )
            seconds = time.monotonic() - started
            if stopped is not None:
                # Disconnect first. If output is left unread, Docker blocks on delivering it
                # and the kill below hangs.
                process.kill()
                # SIGKILL cannot be caught. Fails harmlessly if the run has just ended.
                client.run("kill", "--signal", "KILL", name, check=False)
        finally:
            process.kill()
    state = json.loads(client.run("inspect", "--format", "{{json .State}}", name).stdout)
    if state.get("Running"):
        raise SandboxError(f"container {name} is still running after it was stopped")
    if stopped is not None:
        return SandboxResult(stopped, None, stdout, stderr, seconds)
    if state.get("Error") or state.get("Status") != "exited":
        raise SandboxError(f"container did not run: {state.get('Error') or state.get('Status')}")
    if state.get("OOMKilled"):
        return SandboxResult(Outcome.OUT_OF_MEMORY, None, stdout, stderr, seconds)
    return SandboxResult(Outcome.EXITED, int(state["ExitCode"]), stdout, stderr, seconds)


def _remove(client: DockerClient, name: str) -> None:
    done = client.run("rm", "--force", "--volumes", name, check=False)
    message = done.stderr.decode("utf-8", "replace")
    if done.returncode != 0 and "No such container" not in message:
        raise SandboxError(f"could not remove container {name}: {message.strip()}")


def run_in_sandbox(
    image: str,
    command: Sequence[str],
    files: Optional[Mapping[str, bytes]] = None,
    limits: Limits = Limits(),
    docker: Optional[str] = None,
) -> SandboxResult:
    """Run command in a new container from a local image, then remove the container.

    files are placed read-only in /work, which is also the working directory. Raises
    SandboxError if the sandbox itself fails, so that is never mistaken for a test result.
    A program missing from the image is not a sandbox failure: it exits with code 127.
    """
    if isinstance(command, (str, bytes)) or not command or not command[0]:
        raise SandboxError("command must be a non-empty list of arguments")
    name = f"diffwitness-{uuid.uuid4().hex}"
    with DockerClient(docker) as client, staged_files(files or {}) as work:
        image_id = _image_id(client, image)
        try:
            client.run(*create_arguments(name, image_id, list(command), work, limits))
            return _start_and_wait(client, name, limits)
        finally:
            _remove(client, name)
