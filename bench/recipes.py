"""Hand-written build recipes for benchmark projects (milestone 1).

Each recipe says which Python and requirement files to use, and which existing test to run.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from sandbox.project import Recipe
from sandbox.runner import Limits


@dataclass(frozen=True)
class PairPlan:
    """The recipe and the one test chosen for a PR."""

    recipe: Recipe
    test_id: str
    limits: Limits


PLANS: Dict[str, PairPlan] = {
    # Python 3.9 is the newest version Salt declared at this commit; 3.9.13 was the current
    # 3.9 release on the merge date (2022-05-24). The test is Salt's own, is identical in both
    # versions, and calls SaltCacheLoader.file_client(), the function the PR changes.
    # Salt's test setup refuses to start with a limit below 4096 open files.
    "https://github.com/saltstack/salt/pull/62043": PairPlan(
        recipe=Recipe(
            repository="https://github.com/saltstack/salt",
            python_image="python:3.9.13-bullseye"
            "@sha256:ad3d66018953141b57523c81919695d4c6611313c563c91591496212b5ca1ffd",
            requirements=("requirements/zeromq.txt", "requirements/pytest.txt"),
            environment={"PYTHONPATH": "/src"},
        ),
        test_id="tests/pytests/unit/utils/jinja/test_salt_cache_loader.py::test_mockclient",
        limits=Limits(seconds=180, memory_mib=2048, cpus=2, processes=256, open_files=4096),
    ),
}
