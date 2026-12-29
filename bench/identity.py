"""Canonical GitHub repository identities (sampling rule 1).

A repository is identified by GitHub's numeric repository ID, which stays the same when a
repository is renamed or transferred. GitHub's REST API (GET /repos/{owner}/{repo}) follows
renames, so an old name and a new name resolve to the same ID; for example encode/uvicorn and
Kludex/uvicorn both returned ID 92946971 on 2026-12-30. Forks and related projects have their
own IDs, so they stay separate.

Names are resolved once, with the GitHub CLI, and frozen in a committed JSON file. The split
reads only that file, so it never depends on GitHub's state at the time it runs.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Mapping, Tuple

IDENTITY_FORMAT = "diffwitness-repository-identities/1"
IDENTITY_SOURCE = (
    "GitHub REST API GET /repos/{owner}/{repo} via the GitHub CLI; "
    "it follows renames and transfers"
)
_REPOSITORY_NAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9._-]+$")
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_GH_TIMEOUT_SECONDS = 60


class IdentityError(Exception):
    """A repository identity is missing, malformed or inconsistent."""


@dataclass(frozen=True)
class RepositoryIdentity:
    """GitHub's numeric repository ID and its full name on the day it was resolved."""

    github_id: int
    full_name: str

    @property
    def sort_key(self) -> Tuple[str, int]:
        """Stable order: lower-cased full name, then ID (names are unique ignoring case)."""
        return (self.full_name.lower(), self.github_id)


Fetcher = Callable[[str], RepositoryIdentity]


def validate_repository_name(name: object) -> str:
    """Return name if it looks like owner/repo; reject anything else, including '-' prefixes."""
    if not isinstance(name, str) or _REPOSITORY_NAME.match(name) is None:
        raise IdentityError(f"not an owner/repo name: {name!r}")
    return name


def _identity(github_id: object, full_name: object, context: str) -> RepositoryIdentity:
    if type(github_id) is not int or github_id <= 0:
        raise IdentityError(f"{context}: GitHub ID must be a positive integer, got {github_id!r}")
    return RepositoryIdentity(github_id=github_id, full_name=validate_repository_name(full_name))


def fetch_with_gh(url_repository: str) -> RepositoryIdentity:
    """Ask GitHub, through the authenticated GitHub CLI, for a repository's ID and full name."""
    name = validate_repository_name(url_repository)
    try:
        completed = subprocess.run(
            ["gh", "api", "--method", "GET", f"repos/{name}"],
            capture_output=True,
            text=True,
            timeout=_GH_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise IdentityError(f"could not run the GitHub CLI for {name}: {error}") from error
    if completed.returncode != 0:
        detail = completed.stderr.strip().splitlines()[-1:] or ["no error output"]
        raise IdentityError(f"GitHub lookup failed for {name}: {detail[0]}")
    try:
        data = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise IdentityError(f"GitHub returned invalid JSON for {name}") from error
    if not isinstance(data, dict):
        raise IdentityError(f"GitHub returned an unexpected response for {name}")
    return _identity(data.get("id"), data.get("full_name"), f"GitHub response for {name}")


def check_consistent(table: Mapping[str, RepositoryIdentity]) -> None:
    """One ID must have one full name, and one full name (ignoring case) one ID."""
    name_by_id: Dict[int, str] = {}
    id_by_name: Dict[str, int] = {}
    for url_repository in sorted(table):
        identity = table[url_repository]
        known_name = name_by_id.setdefault(identity.github_id, identity.full_name)
        if known_name != identity.full_name:
            raise IdentityError(
                f"GitHub ID {identity.github_id} has two names: {known_name}, {identity.full_name}"
            )
        known_id = id_by_name.setdefault(identity.full_name.lower(), identity.github_id)
        if known_id != identity.github_id:
            raise IdentityError(f"name {identity.full_name} has two GitHub IDs")


def resolve(
    url_repositories: Iterable[str], fetch: Fetcher = fetch_with_gh
) -> Dict[str, RepositoryIdentity]:
    """Resolve each owner/repo (lower-cased, as in the PR URLs) to its canonical identity."""
    table: Dict[str, RepositoryIdentity] = {}
    for name in sorted({validate_repository_name(item).lower() for item in url_repositories}):
        table[name] = fetch(name)
    check_consistent(table)
    return table


def identities_to_json(
    table: Mapping[str, RepositoryIdentity], resolved_on: str
) -> Dict[str, object]:
    """Serialise the frozen identity table. Key order and entry order are fixed."""
    if _DATE.match(resolved_on) is None:
        raise IdentityError(f"resolved_on_utc must be YYYY-MM-DD, got {resolved_on!r}")
    check_consistent(table)
    entries: List[Dict[str, object]] = [
        {
            "url_repository": name,
            "github_id": table[name].github_id,
            "full_name": table[name].full_name,
        }
        for name in sorted(table)
    ]
    return {
        "format": IDENTITY_FORMAT,
        "source": IDENTITY_SOURCE,
        "resolved_on_utc": resolved_on,
        "repositories": entries,
    }


def identities_from_json(document: object) -> Dict[str, RepositoryIdentity]:
    """Load and validate a frozen identity table written by identities_to_json."""
    if not isinstance(document, dict) or document.get("format") != IDENTITY_FORMAT:
        raise IdentityError(f"not a repository identity file in format {IDENTITY_FORMAT}")
    resolved_on = document.get("resolved_on_utc")
    if not isinstance(resolved_on, str) or _DATE.match(resolved_on) is None:
        raise IdentityError("identity file has no valid resolved_on_utc date")
    entries = document.get("repositories")
    if not isinstance(entries, list):
        raise IdentityError("identity file has no repositories list")
    table: Dict[str, RepositoryIdentity] = {}
    for position, entry in enumerate(entries):
        context = f"identity entry {position}"
        if not isinstance(entry, dict):
            raise IdentityError(f"{context} is not an object")
        name = validate_repository_name(entry.get("url_repository"))
        if name != name.lower():
            raise IdentityError(f"{context}: url_repository must be lower-case, got {name}")
        if name in table:
            raise IdentityError(f"{context}: {name} is listed twice")
        table[name] = _identity(entry.get("github_id"), entry.get("full_name"), context)
    check_consistent(table)
    return table
