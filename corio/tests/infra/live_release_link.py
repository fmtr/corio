"""

Run explicitly with pytest corio/tests/infra/live_release_link.py and SHLINK_API_KEY.

"""

from contextlib import ExitStack
from types import SimpleNamespace
from urllib.parse import quote
from uuid import uuid4

import pytest

from corio import env, https
from corio.infra.release_link import ReleaseLinkAsset, ReleaseLinkProject


def test_live_release_links(monkeypatch):
    name = f"corio-test-{uuid4().hex}"
    extra = f"{name}-extra"
    headers = {"X-Api-Key": env.get("SHLINK_API_KEY")}
    paths = SimpleNamespace(name=name, package_name=name, metadata=SimpleNamespace(org_github="example"))
    parent = SimpleNamespace(paths=paths, repo_url=f"https://github.com/example/{name}", tag="v1.0.0")
    project = ReleaseLinkProject(parent)
    asset = ReleaseLinkAsset(parent)
    links = (*project.links.standard, asset.links.download)
    tags_url = "https://fmtr.link/rest/v3/tags"
    urls = [f"{project.ENDPOINT}/{quote(link.path, safe='')}" for link in links]
    client = https.client

    def check_tags_absent():
        response = client.get(tags_url, headers=headers).raise_for_status()
        assert not {name, extra}.intersection(response.json()["tags"]["data"])

    def delete_tags():
        client.delete(tags_url, params={"tags[]": [name, extra]}, headers=headers).raise_for_status()
        check_tags_absent()

    def delete_link(url):
        response = client.delete(url, params={"ignoreVisits": "true"}, headers=headers)
        assert response.status_code in (204, 404)
        assert client.get(url, headers=headers).status_code == 404

    def reconcile():
        for link in project.links.standard:
            project.reconcile(link)
        asset.release()

    check_tags_absent()
    for url in urls:
        assert client.get(url, headers=headers).status_code == 404

    with ExitStack() as cleanup:
        cleanup.callback(delete_tags)
        for url in urls:
            cleanup.callback(delete_link, url)
        reconcile()
        for link, url in zip(links, urls, strict=True):
            record = client.get(url, headers=headers).raise_for_status().json()
            assert record["tags"] == [name]
            assert record["longUrl"] == link.long
            redirect = client.get(link.short, follow_redirects=False)
            assert redirect.is_redirect
            assert redirect.headers["location"] == link.long

        with monkeypatch.context() as patch:
            for method in ("patch", "post", "put", "delete"):
                patch.setattr(client, method, lambda *args, **kwargs: pytest.fail("unexpected write"))
            reconcile()

        payload = {"longUrl": "https://example.org/", "tags": [extra]}
        client.patch(urls[1], json=payload, headers=headers).raise_for_status()
        reconcile()
        repaired = client.get(urls[1], headers=headers).raise_for_status().json()
        assert repaired["longUrl"] == links[1].long
        assert set(repaired["tags"]) == {extra, name}
