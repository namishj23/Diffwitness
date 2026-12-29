"""Sandbox checks that need no Docker."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sandbox import client as client_module
from sandbox.build import BASE_DOCKERFILE, build_image
from sandbox.client import PROJECT_ROOT, STAGING_ROOT, DockerClient, SandboxError, staged_files
from sandbox.runner import Limits, create_arguments, run_in_sandbox

CANARY = "canary-secret-value"
LOCAL = {"DOCKER_HOST": "unix:///nonexistent.sock"}


class LimitsTest(unittest.TestCase):
    def test_no_limit_can_be_switched_off(self) -> None:
        for name in ("seconds", "memory_mib", "cpus", "processes", "output_bytes", "tmp_mib",
                     "open_files"):
            for value in (0, -1, float("inf"), float("nan")):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    Limits(**{name: value})


class CreateArgumentsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.args = create_arguments("n", "sha256:abc", ["python", "t.py"], Path("/w"), Limits())

    def test_only_one_read_only_mount(self) -> None:
        mounts = [self.args[i + 1] for i, a in enumerate(self.args) if a == "--mount"]
        self.assertEqual(mounts, ["type=bind,src=/w,dst=/work,readonly"])
        for forbidden in ("-v", "--volume", "--privileged", "--cap-add", "--device", "--env-file"):
            self.assertNotIn(forbidden, self.args)

    def test_command_is_passed_as_separate_arguments(self) -> None:
        self.assertEqual(self.args[-4:], ["--entrypoint", "python", "sha256:abc", "t.py"])


class StagingTest(unittest.TestCase):
    def test_writes_then_removes_files_inside_the_project(self) -> None:
        with staged_files({"a/b.py": b"x"}) as folder:
            self.assertIn(PROJECT_ROOT, folder.resolve().parents)
            self.assertEqual((folder / "a/b.py").read_bytes(), b"x")
        self.assertFalse(folder.parent.exists())

    def test_rejects_paths_that_escape(self) -> None:
        for name in ("../x", "/etc/x", "a/../../x", "", "a\0b"):
            with self.subTest(name=name), self.assertRaises(SandboxError):
                with staged_files({name: b""}):
                    pass

    def test_rejects_too_much_data(self) -> None:
        with mock.patch.object(client_module, "MAX_STAGED_BYTES", 3):
            with self.assertRaisesRegex(SandboxError, "exceed"):
                with staged_files({"a": b"1234"}):
                    pass

    def test_refuses_a_staging_folder_that_leads_outside_the_project(self) -> None:
        STAGING_ROOT.mkdir(mode=0o700, exist_ok=True)
        holder = Path(tempfile.mkdtemp(dir=STAGING_ROOT))
        self.addCleanup(shutil.rmtree, holder)
        link = holder / "link"
        link.symlink_to(PROJECT_ROOT.parent)
        for bad in (link, PROJECT_ROOT, PROJECT_ROOT.parent / "elsewhere"):
            with self.subTest(path=bad), mock.patch.object(client_module, "STAGING_ROOT", bad):
                with self.assertRaisesRegex(SandboxError, "may only access"):
                    with staged_files({"a": b""}):
                        pass


class DockerClientTest(unittest.TestCase):
    def test_environment_holds_nothing_from_the_host(self) -> None:
        with mock.patch.dict(os.environ, {**LOCAL, "GITHUB_TOKEN": CANARY, "SSH_AUTH_SOCK": CANARY}):
            with DockerClient(docker="docker") as client:
                self.assertEqual(
                    set(client.environment), {"PATH", "HOME", "DOCKER_CONFIG", "DOCKER_HOST"}
                )
                self.assertNotIn(CANARY, str(client.environment))
                config = Path(client.environment["DOCKER_CONFIG"], "config.json").read_text()
                self.assertNotIn("auth", config)
                self.assertNotIn("credsStore", config)

    def test_refuses_remote_docker(self) -> None:
        for host in ("tcp://example.com:2375", "ssh://user@example.com"):
            with self.subTest(host=host), mock.patch.dict(os.environ, {"DOCKER_HOST": host}):
                with self.assertRaisesRegex(SandboxError, "only a local Docker socket"):
                    with DockerClient(docker="docker"):
                        pass

    def test_docker_failures_are_sandbox_errors(self) -> None:
        with mock.patch.dict(os.environ, LOCAL):
            with DockerClient(docker="/nonexistent/docker") as client:
                with self.assertRaisesRegex(SandboxError, "did not finish"):
                    client.run("version")
            with DockerClient(docker=sys.executable) as client:
                with self.assertRaisesRegex(SandboxError, "docker -c failed"):
                    client.run("-c", "raise SystemExit(1)")
                with self.assertRaisesRegex(SandboxError, "did not finish"):
                    client.run("-c", "import time; time.sleep(30)", timeout=0.2)


class InputValidationTest(unittest.TestCase):
    def test_run_rejects_a_shell_string_or_empty_command(self) -> None:
        for command in ("rm -rf /", [], [""]):
            with self.subTest(command=command), self.assertRaisesRegex(SandboxError, "command"):
                run_in_sandbox("image", command)

    def test_build_rejects_bad_tags_and_missing_dockerfile(self) -> None:
        with self.assertRaisesRegex(SandboxError, "image tags"):
            build_image({"Dockerfile": b""}, "--push")
        with self.assertRaisesRegex(SandboxError, "no Dockerfile"):
            build_image({}, "diffwitness-x:1")

    def test_base_image_is_pinned_by_digest(self) -> None:
        self.assertRegex(BASE_DOCKERFILE.read_text(), r"(?m)^FROM \S+@sha256:[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
