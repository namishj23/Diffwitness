"""The in-container test harness on a small trusted project. Skipped without Docker."""

from __future__ import annotations

import unittest
from concurrent.futures import ThreadPoolExecutor

from sandbox.build import BASE_TAG, build_base_image, build_image
from sandbox.project import repeat_test
from sandbox.results import Status
from sandbox.runner import Limits
from tests.test_sandbox_docker import docker_running

TAG = "diffwitness-test:harness"
PROJECT = b"""
import time, pytest

@pytest.fixture
def broken():
    raise RuntimeError("fixture broke")

def test_passes(): print("hello from the test")
def test_fails(): assert 1 == 2
def test_no_raise():
    with pytest.raises(ValueError): pass
def test_raises(): raise ValueError("boom")
def test_setup(broken): pass
def test_skips(): pytest.skip("not here")
def test_slow(): time.sleep(60)
def test_leaves_a_thread():
    import threading; threading.Thread(target=time.sleep, args=(60,)).start()
def test_exits():
    import os; os._exit(0)
"""
EXPECTED = {
    "test_passes": (Status.PASS, ""), "test_fails": (Status.FAIL, "AssertionError"),
    "test_no_raise": (Status.FAIL, "DID NOT RAISE"), "test_raises": (Status.ERROR, "boom"),
    "test_setup": (Status.ERROR, "fixture broke"), "test_skips": (Status.ERROR, "not here"),
    "test_slow": (Status.TIMEOUT, "time limit"), "test_exits": (Status.ERROR, "found 0"),
    "test_leaves_a_thread": (Status.PASS, ""),
    "test_absent": (Status.ERROR, "collected 0"),
}


@unittest.skipUnless(docker_running(), "Docker is not running")
class HarnessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        build_base_image()
        build_image({
            "Dockerfile": f"FROM {BASE_TAG}\nUSER 0\nRUN pip install -q pytest==7.1.2\n"
                          "COPY test_it.py broken_import.py /src/\n".encode(),
            "test_it.py": PROJECT, "broken_import.py": b"import missing_module\ndef test_x(): pass\n",
        }, TAG)

    def test_each_kind_of_ending_is_recorded_three_times_in_order(self) -> None:
        cases = {f"test_it.py::{name}": want for name, want in EXPECTED.items()}
        cases["broken_import.py::test_x"] = (Status.ERROR, "collected 0")

        def run(test_id: str):
            return test_id, repeat_test(TAG, test_id, Limits(seconds=4))
        with ThreadPoolExecutor(4) as pool:
            for test_id, runs in pool.map(run, cases):
                status, detail = cases[test_id]
                with self.subTest(test_id):
                    self.assertEqual([r.number for r in runs], [1, 2, 3])
                    self.assertEqual([r.status for r in runs], [status] * 3, runs[0])
                    self.assertIn(detail, runs[0].detail)


if __name__ == "__main__":
    unittest.main()
