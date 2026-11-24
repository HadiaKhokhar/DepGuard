import pytest

from app.core.url_validation import InvalidInput, parse_github_url, validate_branch


@pytest.mark.parametrize("url", [
    "https://github.com/pallets/flask",
    "https://github.com/pallets/flask/",
    "https://github.com/pallets/flask.git",
    "https://www.github.com/pallets/flask",
    "https://github.com/pallets/flask/tree/main",
])
def test_valid_urls(url):
    ref = parse_github_url(url)
    assert ref.full_name == "pallets/flask"


@pytest.mark.parametrize("url", [
    "", "   ", "http://github.com/a/b", "ftp://github.com/a/b", "file:///etc/passwd",
    "https://github.com.evil.com/a/b", "https://evil.com/a/b",
    "https://user:pw@github.com/a/b", "https://github.com:8443/a/b",
    "https://github.com/onlyowner", "https://github.com/a/..", "https://github.com/-bad/repo",
    "https://github.com/a/b c", "git@github.com:a/b.git", "https://github.com\\@evil.com/a/b",
    "https://169.254.169.254/latest/meta-data",
])
def test_invalid_urls(url):
    with pytest.raises(InvalidInput):
        parse_github_url(url)


def test_valid_branches():
    assert validate_branch("main") == "main"
    assert validate_branch("feature/login-fix") == "feature/login-fix"
    assert validate_branch("") is None
    assert validate_branch(None) is None


@pytest.mark.parametrize("branch", ["..", "a..b", "-x", "a b", "$(rm -rf)", "/abs", "a//b", "x/"])
def test_invalid_branches(branch):
    with pytest.raises(InvalidInput):
        validate_branch(branch)
