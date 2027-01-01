"""What a reviewer may know about a pull request: five fields and nothing else (Roadmap v2 p.3)."""

from __future__ import annotations

import re
from dataclasses import dataclass, fields

_COMMIT = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class ReviewInput:
    """Never add a field here. Comments, labels, folder names, PR numbers and links stay out."""

    title: str
    description: str
    diff: str
    before: str
    after: str

    def __post_init__(self) -> None:
        for field in fields(self):
            if not isinstance(getattr(self, field.name), str):
                raise TypeError(f"{field.name} must be text")
        if not self.diff.strip():
            raise ValueError("there is nothing to review: the diff is empty")
        for commit in (self.before, self.after):
            if _COMMIT.match(commit) is None:
                raise ValueError(f"not a full commit ID: {commit!r}")
