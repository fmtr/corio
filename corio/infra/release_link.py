from __future__ import annotations

from functools import cached_property
from urllib.parse import quote

from corio import env, https
from corio.infra.releaser import Release, Releaser
from corio.inherit import Inherit


class Links(Inherit[Releaser]):
    @cached_property
    def homepage(self) -> Homepage:
        return Homepage(self)

    @cached_property
    def documentation(self) -> Documentation:
        return Documentation(self)

    @cached_property
    def source(self) -> Source:
        return Source(self)

    @cached_property
    def issues(self) -> Issues:
        return Issues(self)

    @cached_property
    def download(self) -> Download:
        return Download(self)

    @property
    def standard(self) -> tuple[Link, ...]:
        return self.homepage, self.documentation, self.source, self.issues


class Link(Inherit[Links]):
    DOMAIN = "https://fmtr.link"
    TEMPLATE_PATH = "{project}"
    TEMPLATE_DIRECT = "{repo_url}"

    @property
    def path(self) -> str:
        return self.TEMPLATE_PATH.format(project=self.paths.name)

    @property
    def short(self) -> str:
        return f"{self.DOMAIN}/{self.path}"

    @property
    def long(self) -> str:
        return self.TEMPLATE_DIRECT.format(
            repo_url=self.repo_url, org=self.paths.metadata.org_github, project=self.paths.name,
        )


class Homepage(Link):
    pass


class Documentation(Link):
    TEMPLATE_PATH = "{project}/doc"
    TEMPLATE_DIRECT = "https://{org}.github.io/{project}/"


class Source(Link):
    TEMPLATE_PATH = "{project}/source"


class Issues(Link):
    TEMPLATE_PATH = "{project}/issues"
    TEMPLATE_DIRECT = "{repo_url}/issues"


class Download(Link):
    TEMPLATE_PATH = "{project}/download"
    TEMPLATE_DIRECT = "{repo_url}/releases/download/{tag}/{package}.tapp"

    @property
    def long(self) -> str:
        return self.TEMPLATE_DIRECT.format(repo_url=self.repo_url, tag=self.tag, package=self.paths.package_name)


class ReleaseLink(Release):
    ENDPOINT = f"{Link.DOMAIN}/rest/v3/short-urls"

    @cached_property
    def links(self) -> Links:
        return Links(self.inherit_parent)

    def reconcile(self, link: Link) -> None:
        destination = link.long
        headers = {"X-Api-Key": env.get("SHLINK_API_KEY")}
        tag = self.paths.name
        code = quote(link.path, safe="")
        url = f"{self.ENDPOINT}/{code}"
        response = https.client.get(url, headers=headers)
        if response.status_code == 404:
            payload = {"customSlug": link.path, "longUrl": destination, "tags": [tag]}
            https.client.post(self.ENDPOINT, headers=headers, json=payload).raise_for_status()
            return

        response.raise_for_status()
        current = response.json()
        changes: dict[str, str | list[str]] = {}
        if current["longUrl"] != destination:
            changes["longUrl"] = destination
        if tag not in current["tags"]:
            changes["tags"] = [*current["tags"], tag]
        if changes:
            https.client.patch(url, headers=headers, json=changes).raise_for_status()


class ReleaseLinkProject(ReleaseLink):
    def prepare(self) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.token}"}
        response = https.client.get(self.repo_api_url, headers=headers)
        response.raise_for_status()
        visibility = response.json()["visibility"]
        if visibility not in ("public", "private", "internal"):
            raise ValueError(f"Unknown repository visibility: {visibility}")
        self.inherit_parent.is_public = visibility == "public"
        urls = {}
        for link in self.links.standard:
            if self.is_public:
                self.reconcile(link)
            urls[type(link).__name__] = link.short if self.is_public else link.long
        return urls


class ReleaseLinkAsset(ReleaseLink):
    def release(self) -> None:
        self.reconcile(self.links.download)
