import httpx
import pytest

from app.core.url_validation import RepoRef
from app.services import github_service as gh

REF = RepoRef("o", "r")
REPO_JSON = {
    "full_name": "o/r", "default_branch": "main", "private": False,
    "html_url": "https://github.com/o/r",
}


def make_client(routes: dict) -> gh.GitHubClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return routes.get(request.url.path, httpx.Response(404, json={"message": "Not Found"}))
    return gh.GitHubClient(transport=httpx.MockTransport(handler))


def test_snapshot_success_and_unsupported_detection():
    client = make_client({
        "/repos/o/r": httpx.Response(200, json=REPO_JSON),
        "/repos/o/r/contents": httpx.Response(200, json=[
            {"name": "package.json", "type": "file"},
            {"name": "requirements.txt", "type": "file"},
            {"name": "src", "type": "dir"},
        ]),
        "/repos/o/r/contents/package.json": httpx.Response(200, text='{"name":"x"}'),
    })
    snap = client.fetch_snapshot(REF)
    assert snap.branch == "main"
    assert snap.files == {"package.json": '{"name":"x"}'}
    assert snap.unsupported == [{"file": "requirements.txt", "ecosystem": "python"}]


def test_repository_not_found():
    with pytest.raises(gh.RepositoryNotFound):
        make_client({}).fetch_snapshot(REF)


def test_private_repository_is_hidden():
    client = make_client({"/repos/o/r": httpx.Response(200, json={**REPO_JSON, "private": True})})
    with pytest.raises(gh.RepositoryNotFound):
        client.fetch_snapshot(REF)


def test_rate_limit():
    client = make_client({
        "/repos/o/r": httpx.Response(403, headers={"x-ratelimit-remaining": "0"}, json={}),
    })
    with pytest.raises(gh.RateLimited):
        client.fetch_snapshot(REF)


def test_branch_not_found():
    client = make_client({"/repos/o/r": httpx.Response(200, json=REPO_JSON)})
    with pytest.raises(gh.BranchNotFound):
        client.fetch_snapshot(REF, "nope")


def test_file_too_large(monkeypatch):
    monkeypatch.setattr(gh, "MAX_FILE_BYTES", 10)
    client = make_client({
        "/repos/o/r": httpx.Response(200, json=REPO_JSON),
        "/repos/o/r/contents": httpx.Response(200, json=[{"name": "package.json", "type": "file"}]),
        "/repos/o/r/contents/package.json": httpx.Response(200, content=b"x" * 100),
    })
    with pytest.raises(gh.FileTooLarge):
        client.fetch_snapshot(REF)


def test_redirects_are_not_followed():
    client = make_client({
        "/repos/o/r": httpx.Response(301, headers={"location": "https://evil.example/"}),
    })
    with pytest.raises(gh.GitHubError):
        client.fetch_snapshot(REF)
