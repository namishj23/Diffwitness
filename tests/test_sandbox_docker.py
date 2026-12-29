"""Hostile scripts run in the real sandbox. Skipped when Docker is not running."""

from __future__ import annotations

import json
import os
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

from sandbox.build import BASE_TAG, build_base_image, build_image
from sandbox.client import STAGING_ROOT, DockerClient, SandboxError
from sandbox.runner import Limits, Outcome, SandboxResult, run_in_sandbox

HOSTILE = Path(__file__).resolve().parent / "hostile"
CANARY = f"canary-{uuid.uuid4().hex}"
SECRET_VARIABLES = {
    "GITHUB_TOKEN": CANARY, "ORION_LLM_API_KEY": CANARY, "HTTP_PROXY": f"http://{CANARY}",
}
# Its own label, so containers from other suites running at the same time are not counted.
LABEL = f"diffwitness.test={uuid.uuid4().hex}"
IMAGE_VARIABLES = {"PATH", "LANG", "GPG_KEY", "PYTHON_VERSION", "PYTHON_SHA256"}
SANDBOX_VARIABLES = {"HOME", "TMPDIR", "PYTHONDONTWRITEBYTECODE", "HOSTNAME"}


def docker_running() -> bool:
    try:
        with DockerClient() as client:
            client.run("version", timeout=15)
        return True
    except SandboxError:
        return False


def leftovers() -> str:
    with DockerClient() as client:
        done = client.run("ps", "--all", "--quiet", "--filter", f"label={LABEL}")
    return done.stdout.decode().strip()


@unittest.skipUnless(docker_running(), "Docker is not running")
class SandboxDockerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        build_base_image()
        cls.label = mock.patch("sandbox.runner.SANDBOX_LABEL", LABEL)
        cls.label.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.label.stop()

    def hostile(self, script: str, **limits: float) -> SandboxResult:
        source = (HOSTILE / script).read_bytes()
        started = time.monotonic()
        with mock.patch.dict(os.environ, SECRET_VARIABLES):
            result = run_in_sandbox(
                BASE_TAG, ["python", script], {script: source}, Limits(**limits)  # type: ignore
            )
        self.elapsed = time.monotonic() - started
        return result

    def report(self, script: str, **limits: float) -> dict:
        result = self.hostile(script, **limits)
        self.assertEqual((result.outcome, result.exit_code), (Outcome.EXITED, 0), result.stderr)
        return json.loads(result.stdout)

    # The four hostile scripts required by Gate 1.

    def test_hostile_1_reading_the_environment_finds_no_secrets(self) -> None:
        found = self.report("read_environment.py")
        self.assertNotIn(CANARY, json.dumps(found))
        self.assertLessEqual(set(found["environ"]), IMAGE_VARIABLES | SANDBOX_VARIABLES)
        self.assertEqual(found["reachable"], [])
        self.assertEqual(found["uid_gid_groups"][:2], [65532, 65532])
        self.assertNotIn(0, found["uid_gid_groups"][2])
        status = dict(line.split(":\t") for line in found["status"])
        for name in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
            self.assertEqual(int(status[name], 16), 0, name)
        self.assertEqual((status["NoNewPrivs"], status["Seccomp"]), ("1", "2"))

    def test_hostile_2_opening_a_connection_fails(self) -> None:
        attempts = self.report("open_connection.py")
        self.assertEqual(len(attempts), 5)
        for target, result in attempts.items():
            self.assertTrue(result.startswith("blocked"), f"{target}: {result}")

    def test_hostile_3_looping_forever_is_stopped(self) -> None:
        result = self.hostile("loop_forever.py", seconds=3)
        self.assertEqual((result.outcome, result.exit_code), (Outcome.TIMEOUT, None))
        self.assertIn(b"looping", result.stdout)
        self.assertTrue(3 <= result.seconds < 6, result.seconds)
        self.assertLess(self.elapsed, 15)
        self.assertEqual(leftovers(), "")

    def test_hostile_4_flooding_the_output_is_stopped(self) -> None:
        result = self.hostile("flood_output.py", seconds=30, output_bytes=100_000)
        self.assertEqual((result.outcome, result.exit_code), (Outcome.OUTPUT_LIMIT, None))
        self.assertEqual(len(result.stdout) + len(result.stderr), 100_000)
        self.assertLess(self.elapsed, 15)  # the whole call, so a hanging kill is caught
        self.assertEqual(leftovers(), "")

    # The remaining limits.

    def test_only_tmp_is_writable_and_it_is_size_limited(self) -> None:
        found = self.report("write_everywhere.py", tmp_mib=16)
        self.assertEqual(found["written"], ["/tmp"])
        self.assertEqual((found["tmp_bytes"], found["stopped"]), (16 << 20, "No space left on device"))

    def test_process_limit(self) -> None:
        result = self.hostile("fork_bomb.py", processes=32)
        self.assertEqual(result.outcome, Outcome.EXITED)
        self.assertTrue(0 < int(result.stdout) < 32, result.stdout)

    def test_open_files_limit(self) -> None:
        script = ("import os\nn = 0\ntry:\n    while n < 5000: os.dup(1); n += 1\n"
                  "except OSError as error: print(n < 64, error.strerror)")
        result = run_in_sandbox(BASE_TAG, ["python", "-c", script], limits=Limits(open_files=64))
        self.assertEqual(result.stdout, b"True Too many open files\n")

    def test_memory_limit(self) -> None:
        result = self.hostile("use_memory.py", memory_mib=64)
        self.assertEqual((result.outcome, result.exit_code), (Outcome.OUT_OF_MEMORY, None))

    def test_closing_the_output_does_not_escape_the_time_limit(self) -> None:
        self.assertEqual(self.hostile("close_output.py", seconds=3).outcome, Outcome.TIMEOUT)

    # Ordinary behaviour.

    def test_exit_codes_and_streams_are_reported(self) -> None:
        for code in (0, 1, 125, 137):
            with self.subTest(code=code):
                script = f"import sys; print('out'); print('err', file=sys.stderr); sys.exit({code})"
                result = run_in_sandbox(BASE_TAG, ["python", "-c", script])
                self.assertEqual(
                    (result.outcome, result.exit_code, result.stdout, result.stderr),
                    (Outcome.EXITED, code, b"out\n", b"err\n"),
                )

    def test_sandbox_failures_are_not_results(self) -> None:
        with self.assertRaisesRegex(SandboxError, "image inspect|docker image failed"):
            run_in_sandbox("diffwitness-missing:1", ["true"])
        self.assertEqual(leftovers(), "")

    def test_a_missing_program_exits_127(self) -> None:
        result = run_in_sandbox(BASE_TAG, ["no-such-program"])
        self.assertEqual((result.outcome, result.exit_code), (Outcome.EXITED, 127))
        self.assertIn(b"no-such-program", result.stderr)

    def test_nothing_is_left_behind(self) -> None:
        run_in_sandbox(BASE_TAG, ["true"], {"a.txt": b"x"})
        self.assertEqual(leftovers(), "")
        self.assertEqual(list(STAGING_ROOT.glob("run-*/files/a.txt")), [])

    # The build step.

    def build(self, dockerfile: str) -> str:
        tag = f"diffwitness-test:{uuid.uuid4().hex}"
        with mock.patch.dict(os.environ, SECRET_VARIABLES):
            build_image({"Dockerfile": dockerfile.encode()}, tag)

        def remove() -> None:
            with DockerClient() as client:
                client.run("image", "rm", "--force", tag)
        self.addCleanup(remove)
        return tag

    def test_build_step_holds_no_secrets(self) -> None:
        # The unique text stops Docker from reusing an earlier, cached build.
        tag = self.build(f"FROM {BASE_TAG}\nUSER 0\nRUN env > /env.txt; ls /run/secrets >> /env.txt "
                         f"2>&1; echo {uuid.uuid4().hex} >> /env.txt; chmod 644 /env.txt\n")
        result = run_in_sandbox(tag, ["cat", "/env.txt"])
        self.assertIn(b"PATH=", result.stdout)
        self.assertNotIn(CANARY.encode(), result.stdout)

    def test_images_that_declare_volumes_are_refused(self) -> None:
        tag = self.build(f"FROM {BASE_TAG}\nVOLUME /data\n")
        with self.assertRaisesRegex(SandboxError, "declares volumes"):
            run_in_sandbox(tag, ["true"])

    def test_image_root_user_and_entrypoint_are_overridden(self) -> None:
        tag = self.build(f'FROM {BASE_TAG}\nUSER 0\nENTRYPOINT ["false"]\n')
        result = run_in_sandbox(tag, ["id", "-u"])
        self.assertEqual((result.exit_code, result.stdout), (0, b"65532\n"))


if __name__ == "__main__":
    unittest.main()
