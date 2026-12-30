import json

import httpx
import pytest

from corio import https
from corio.constants import Constants
from corio.infra.incrementor_pyproject import IncrementorPyproject
from corio.infra.release_link import ReleaseLinkProject
from corio.path import Path
from corio.tests.release_fixture import ReleaseRepoFixture


@pytest.fixture
def target(tmp_path, monkeypatch):
    scenario = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False, with_changelog=False, with_addon=False)
    monkeypatch.setenv(Constants.GITHUB_TOKEN_KEY, "fixture")
    monkeypatch.delenv("SHLINK_API_KEY", raising=False)
    return scenario.project.releaser


@pytest.mark.parametrize("visibility", ["private", "internal"])
def test_nonpublic_only_contacts_github(target, monkeypatch, visibility):
    def respond(request):
        assert str(request.url) == target.repo_api_url
        assert request.headers["Authorization"] == "Bearer fixture"
        return httpx.Response(200, json={"visibility": visibility})

    monkeypatch.setattr(https, "client", httpx.Client(transport=httpx.MockTransport(respond)))
    target.project_urls = ReleaseLinkProject(target).prepare()
    incrementor = IncrementorPyproject(target)
    data = incrementor.path.read_toml()
    data["project"]["urls"] = {"Extra": "https://example.org"}
    assert incrementor._enrich_toml(data)["project"]["urls"] == {
        "Homepage": target.repo_url,
        "Documentation": f"https://{target.paths.metadata.org_github}.github.io/{target.paths.name}/",
        "Source": target.repo_url,
        "Issues": f"{target.repo_url}/issues",
    }


def test_sync_preserves_urls(target):
    incrementor = IncrementorPyproject(target)
    data = incrementor.path.read_toml()
    data["project"]["urls"] = {"Homepage": "https://example.org"}
    assert incrementor._enrich_toml(data)["project"]["urls"] == {"Homepage": "https://example.org"}


def test_public_repair_and_repeat(target, monkeypatch):
    monkeypatch.setenv("SHLINK_API_KEY", "fixture-link")
    name = target.paths.name
    links = {
        name: {"longUrl": target.repo_url, "tags": ["other"]},
        f"{name}/source": {"longUrl": "https://example.org", "tags": [name]},
    }
    writes = []

    def respond(request):
        if str(request.url) == target.repo_api_url:
            return httpx.Response(200, json={"visibility": "public"})
        assert request.headers["X-Api-Key"] == "fixture-link"
        assert "authorization" not in request.headers
        slug = request.url.path.removeprefix("/rest/v3/short-urls/")
        if request.method == "GET":
            if slug not in links:
                return httpx.Response(404)
            return httpx.Response(200, json=links[slug])
        payload = json.loads(request.content)
        writes.append(request.method)
        if request.method == "POST":
            slug = payload.pop("customSlug")
            links[slug] = payload
        else:
            links[slug].update(payload)
        return httpx.Response(200, json=links[slug])

    monkeypatch.setattr(https, "client", httpx.Client(transport=httpx.MockTransport(respond)))
    base = f"https://fmtr.link/{name}"
    for _ in range(2):
        assert ReleaseLinkProject(target).prepare() == {
            "Homepage": base, "Documentation": f"{base}/doc",
            "Source": f"{base}/source", "Issues": f"{base}/issues",
        }
    assert sorted(writes) == ["PATCH", "PATCH", "POST", "POST"]
    assert links[name]["tags"] == ["other", name]
    assert all(name in link["tags"] for link in links.values())
    assert links[f"{name}/source"]["longUrl"] == target.repo_url
    assert links[f"{name}/issues"]["longUrl"] == f"{target.repo_url}/issues"


@pytest.mark.parametrize("failure", ["github", "links"])
def test_failure_before_increment(target, monkeypatch, failure):
    monkeypatch.setenv("SHLINK_API_KEY", "fixture-link")
    monkeypatch.setenv(Constants.PACKAGE_INDEX_PRIVATE_TOKEN_KEY, "fixture-index")
    monkeypatch.setattr(type(target.repo), "fetch", lambda self: None)
    monkeypatch.setattr(type(target), "increment", lambda self: pytest.fail("premature increment"))

    def respond(request):
        if failure == "links" and str(request.url) == target.repo_api_url:
            return httpx.Response(200, json={"visibility": "public"})
        return httpx.Response(503)

    monkeypatch.setattr(https, "client", httpx.Client(transport=httpx.MockTransport(respond)))
    with pytest.raises(httpx.HTTPStatusError):
        target.run()
