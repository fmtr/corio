from functools import cached_property

from corio import Path, env, https, iterator
from corio.infra.releaser import (
    Incrementor,
    Packager,
    IncrementorChangelog,
    IncrementorVersion,
    Release,
    ReleaseDocumentation,
    ReleaseGithub,
    Releaser,
)
from tappack import package as tappack_package


class IncrementorManifest(Incrementor):
    """

    Increments the Berry manifest version.

    """

    def __init__(self, parent: Releaser) -> None:
        """

        Initialize the incrementor and track the original file bytes

        """
        super().__init__(parent)
        self._original: bytes | None = None

    @property
    def path(self) -> Path:
        """

        Return the manifest path

        """
        return self.paths.manifest_path

    def apply(self) -> Path:
        """

        Write the new version into the manifest

        """
        manifest = self.paths.manifest
        self._original = self.path.read_bytes()
        manifest.metadata.version = str(self.version)
        data = manifest.model_dump(mode="json", by_alias=True, exclude_unset=True)
        self.path.write_data(data)
        return self.path

    def rollback(self) -> None:
        if self._original is None:
            return

        self.path.write_bytes(self._original)
        self._original = None


class IncrementorTappack(Incrementor):
    """

    Builds the Tappack archive for the release.

    """

    @property
    def package_files(self) -> list[Path]:
        """

        Select names from the release index; TAPPack reads their working-tree bytes.

        """
        package_root = self.paths.path.relative_to(self.paths.repo)
        paths = (Path(entry.path) for entry in self.index)
        return [path.relative_to(package_root) for path in paths if path.is_relative_to(package_root)]

    def apply(self) -> Path:
        """

        Build the Tappack archive at the new version

        """
        package = tappack_package.Package(
            self.paths.path,
            version=str(self.version),
            include_files=self.package_files,
        )
        self.asset = (f"{package.name}.tapp", package.build_archive().getvalue())
        return package.autoexec_path


class ReleaseShortlink(Release):
    """

    Points the project short link at the released Tappack asset.

    """
    TOKEN_KEY = "SHLINK_API_KEY"
    URL = "https://fmtr.link/rest/v3/short-urls/{}"

    @property
    def token(self) -> str:
        """

        Return the Shlink API token

        """
        return env.get(self.TOKEN_KEY)

    @property
    def asset_url(self) -> str:
        """

        Return the GitHub download URL for the Tappack asset

        """
        filename = f"{self.paths.package_name}.tapp"
        return f"{self.repo_url}/releases/download/{self.tag}/{filename}"

    def release(self) -> None:
        """

        Update the short link to the released asset

        """
        url = self.URL.format(self.paths.metadata.link_id)
        response = https.client.patch(
            url,
            json={"longUrl": self.asset_url},
            headers={
                "Content-Type": "application/json",
                "X-Api-Key": self.token,
            },
        )
        response.raise_for_status()


class ReleaserBerry(Releaser):
    """

    Release orchestrator for Tappack Berry projects.

    """

    @property
    def should_build_image(self) -> bool:
        """

        Berry projects never build container images

        """
        return False

    @property
    def assets(self) -> dict[str, bytes]:
        """

        Return the Tappack archive as a release asset

        """
        incrementor = self.incrementors.cls[IncrementorTappack]
        name, content = incrementor.asset
        return {name: content}

    @cached_property
    def incrementors(self) -> iterator.ilist[Incrementor]:
        """

        Return the Berry release incrementors

        """
        return iterator.ilist[Incrementor](
            [
                IncrementorVersion(self),
                IncrementorManifest(self),
                IncrementorTappack(self),
                IncrementorChangelog(self),
            ]
        )

    @property
    def packagers(self) -> list[Packager]:
        """

        Berry projects build no Python distributions

        """
        return []

    @property
    def releases(self) -> list[Release]:
        """

        Return the Berry release targets, adding the short link when configured

        """
        releases = [ReleaseGithub(self), ReleaseDocumentation(self)]
        if self.paths.metadata.link_id:
            releases.append(ReleaseShortlink(self))
        return releases
