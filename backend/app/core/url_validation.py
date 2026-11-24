"""Strict validation of user-supplied repository URLs and branch names.

Only https://github.com/<owner>/<repo> is accepted. Nothing the user types is
ever used as a hostname: later code builds API URLs from the validated
owner/name only. That is our SSRF defence.
"""
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

ALLOWED_HOSTS = {"github.com", "www.github.com"}
_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")


class InvalidInput(ValueError):
    """Raised for a bad URL or branch. The message is safe to show to the user."""


@dataclass(frozen=True)
class RepoRef:
    owner: str
    name: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"


def parse_github_url(raw: str) -> RepoRef:
    if not isinstance(raw, str) or not raw.strip():
        raise InvalidInput("Enter a GitHub repository URL.")
    raw = raw.strip()
    if len(raw) > 300 or re.search(r"\s", raw):
        raise InvalidInput("The URL is not valid.")
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError:
        raise InvalidInput("The URL is not valid.")
    if parts.scheme != "https":
        raise InvalidInput("The URL must start with https://")
    if parts.username or parts.password or port is not None:
        raise InvalidInput("The URL must not contain credentials or a port.")
    if parts.hostname not in ALLOWED_HOSTS:
        raise InvalidInput("Only github.com repositories are supported.")

    segments = [s for s in parts.path.split("/") if s]
    if len(segments) < 2:
        raise InvalidInput("Use the form https://github.com/owner/repository")
    owner, name = segments[0], segments[1]
    if name.endswith(".git"):
        name = name[:-4]
    if not _OWNER_RE.match(owner) or owner.endswith("-") or "--" in owner:
        raise InvalidInput("The repository owner name is not valid.")
    if not _REPO_RE.match(name) or name in {".", ".."}:
        raise InvalidInput("The repository name is not valid.")
    return RepoRef(owner=owner, name=name)


def validate_branch(branch: str | None) -> str | None:
    """Returns a clean branch name, or None to mean 'use the default branch'."""
    if branch is None or not branch.strip():
        return None
    branch = branch.strip()
    if (
        not _BRANCH_RE.match(branch)
        or ".." in branch
        or "//" in branch
        or branch.startswith(("-", "/"))
        or branch.endswith("/")
    ):
        raise InvalidInput("The branch name is not valid.")
    return branch
