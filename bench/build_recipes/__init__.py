"""Build recipes for the 134 PRs that milestone 1 did not build, one module per group.

Each module has PLANS (PR link to BuildPlan) and CAUSES (PR link to the named cause of a build
that cannot be made to work). The rules, from DECISIONS.md D39 and bench/recipes.py:
- Python: a version the project declared at the before commit, at the patch release current on
  the merge date. Where no image of it runs on arm64, or uv does not support it, the closest one
  that works, with a comment saying so.
- Packages: the project's own requirement files where they fit, plus pytest and only what the
  import or the build needs. uv limits every package to releases published by the merge date.
- Written without seeing labels, and without running any project test.
"""

from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass
from typing import Dict, Tuple

from sandbox.project import Recipe


@dataclass(frozen=True)
class BuildPlan:
    """How to build one PR, and what the before version must be able to import."""

    recipe: Recipe
    imports: Tuple[str, ...]


def load() -> Tuple[Dict[str, BuildPlan], Dict[str, str]]:
    """Every plan and named cause. Refuses a PR that two modules claim."""
    plans: Dict[str, BuildPlan] = {}
    causes: Dict[str, str] = {}
    for module in sorted(pkgutil.iter_modules(__path__), key=lambda found: found.name):
        group = importlib.import_module(f"{__name__}.{module.name}")
        repeated = (set(plans) & set(group.PLANS)) | (set(causes) & set(group.CAUSES))
        if repeated:
            raise ValueError(f"planned in two modules: {sorted(repeated)}")
        plans.update(group.PLANS)
        causes.update(group.CAUSES)
    return plans, causes
