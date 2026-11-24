"""Read-only GitHub REST client for PUBLIC repositories.

Safety rules:
  - The host is fixed (api.github.com). URLs are built only from validated owner/name.
  - Redirects are NOT followed, so a response can never send us to another host
    (and the token is only ever sent to api.github.com).
  - Every request has a timeout, and every file has a size cap.
  - Repository code is never executed: we only download a few text files.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from app.core.url_validation import RepoRef

API_BASE = "https://api.github.com"
SUPPORTED_FILES = ("package.json", "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock")
UNSUPPORTED_MARKERS = {
    "requirements.txt": "python", "pyproject.toml": "python", "Pipfile": "python",
    "poetry.lock": "python", "pom.xml": "java", "build.gradle": "java",
    "Cargo.toml": "rust", "go.mod": "go", "composer.json": "php", "Gemfile": "ruby",
}
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_SCAN_SECONDS = 120
TIMEOUT = httpx.Timeout(10.0, connect=5.0)


class GitHubError(Exception):
    """Message is safe to show to the user."""


class RepositoryNotFound(GitHubError):
    pass


class BranchNotFound(GitHubError):
    pass


class RateLimited(GitHubError):
    pass


class FileTooLarge(GitHubError):
    pass


@dataclass
class RepoInfo:
    full_name: str
    default_branch: str
    html_url: str


@dataclass
class RepositorySnapshot:
    info: RepoInfo
    branch: str
    files: dict[str, str]          # supported files that were downloaded
    root_files: list[str]          # supported files present at the repo root
    unsupported: list[dict]        # manifests of other ecosystems


class GitHubClient:
    def __init__(self, token: str | None = None, transport: httpx.BaseTransport | None = None):
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DepGuard-Scanner",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(
            base_url=API_BASE, headers=headers, timeout=TIMEOUT,
            follow_redirects=False, transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    # ---- error handling -------------------------------------------------
    @staticmethod
    def _raise_http(response: httpx.Response) -> None:
        code = response.status_code
        if code == 429 or (code == 403 and response.headers.get("x-ratelimit-remaining") == "0"):
            raise RateLimited(
                "GitHub API rate limit reached. Add a GITHUB_TOKEN to backend/.env or try again later."
            )
        if code == 403:
            raise GitHubError("GitHub refused the request (HTTP 403).")
        if code in (301, 302, 307, 308):
            raise GitHubError("The repository has moved or been renamed. Use its current URL.")
        if code == 409:
            raise GitHubError("The repository is empty.")
        raise GitHubError(f"GitHub returned an unexpected response (HTTP {code}).")

    # ---- API calls ------------------------------------------------------
    def get_repo(self, ref: RepoRef) -> RepoInfo:
        response = self._client.get(f"/repos/{ref.owner}/{ref.name}")
        if response.status_code == 404:
            raise RepositoryNotFound("Repository not found, or it is not public.")
        if response.status_code != 200:
            self._raise_http(response)
        try:
            data = response.json()
        except ValueError:
            raise GitHubError("GitHub returned an unreadable response.")
        if data.get("private"):
            raise RepositoryNotFound("Repository not found, or it is not public.")
        return RepoInfo(
            full_name=str(data.get("full_name", ref.full_name)),
            default_branch=str(data.get("default_branch") or "main"),
            html_url=str(data.get("html_url", ref.url)),
        )

    def list_root(self, ref: RepoRef, branch: str) -> list[dict]:
        response = self._client.get(f"/repos/{ref.owner}/{ref.name}/contents", params={"ref": branch})
        if response.status_code == 404:
            raise BranchNotFound(f"Branch '{branch}' was not found.")
        if response.status_code != 200:
            self._raise_http(response)
        try:
            data = response.json()
        except ValueError:
            raise GitHubError("GitHub returned an unreadable response.")
        if not isinstance(data, list):
            raise GitHubError("Unexpected repository listing from GitHub.")
        return [e for e in data if isinstance(e, dict)]

    def fetch_file(self, ref: RepoRef, branch: str, path: str) -> str | None:
        """Downloads one text file, enforcing MAX_FILE_BYTES while streaming."""
        headers = {"Accept": "application/vnd.github.raw+json"}
        with self._client.stream(
            "GET", f"/repos/{ref.owner}/{ref.name}/contents/{path}",
            params={"ref": branch}, headers=headers,
        ) as response:
            if response.status_code == 404:
                return None
            if response.status_code != 200:
                self._raise_http(response)
            declared = response.headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > MAX_FILE_BYTES:
                raise FileTooLarge(f"{path} is larger than the {MAX_FILE_BYTES // (1024 * 1024)} MB limit.")
            buffer = bytearray()
            for chunk in response.iter_bytes():
                buffer.extend(chunk)
                if len(buffer) > MAX_FILE_BYTES:
                    raise FileTooLarge(f"{path} is larger than the {MAX_FILE_BYTES // (1024 * 1024)} MB limit.")
        try:
            return buffer.decode("utf-8")
        except UnicodeDecodeError:
            raise GitHubError(f"{path} is not a readable text file.")

    # ---- main entry point -------------------------------------------------
    def fetch_snapshot(self, ref: RepoRef, requested_branch: str | None = None) -> RepositorySnapshot:
        try:
            return self._fetch_snapshot(ref, requested_branch)
        except httpx.TimeoutException:
            raise GitHubError("GitHub took too long to respond. Try again.")
        except httpx.HTTPError:
            raise GitHubError("Could not reach GitHub. Check the network connection.")

    def _fetch_snapshot(self, ref: RepoRef, requested_branch: str | None) -> RepositorySnapshot:
        started = time.monotonic()
        info = self.get_repo(ref)
        branch = requested_branch or info.default_branch
        entries = self.list_root(ref, branch)
        names = {str(e.get("name")) for e in entries if e.get("type") == "file"}

        files: dict[str, str] = {}
        for filename in SUPPORTED_FILES:
            if filename not in names:
                continue
            if time.monotonic() - started > MAX_SCAN_SECONDS:
                raise GitHubError("The scan time limit was reached while downloading files.")
            text = self.fetch_file(ref, branch, filename)
            if text is not None:
                files[filename] = text

        unsupported = [
            {"file": n, "ecosystem": eco} for n, eco in UNSUPPORTED_MARKERS.items() if n in names
        ]
        return RepositorySnapshot(
            info=info, branch=branch, files=files,
            root_files=[n for n in SUPPORTED_FILES if n in names], unsupported=unsupported,
        )
