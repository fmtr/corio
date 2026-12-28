from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from corio import api as api
from corio.infra.releaser import ReleaseDocumentation
from corio.paths import paths

if TYPE_CHECKING:
    from corio.infra.project import Project
    from corio.infra.project_berry import ProjectBerry

ProjectName = Literal[*sorted(path.name for path in paths.dev_repo.iterdir() if path.is_dir())]


def project_for_name(name: str, *, pinned: str | None = None, pre: bool = False) -> Project | ProjectBerry:
    """

    Return the project object for a repository name

    """
    path = paths.dev_repo / name
    if (path / "pyproject.toml").is_file():
        from corio.infra.project import Project

        return Project(name, pinned=pinned, pre=pre, path=path)

    from corio.infra.project_berry import ProjectBerry

    return ProjectBerry(path, pinned=pinned, pre=pre)


class Api(api.Base):
    TITLE = 'Infrastructure API'
    URL_DOCS = '/'
    PORT = api.Base.PORT + paths.metadata.port

    @property
    def ENDPOINTS(self) -> list[type]:
        """

        Infrastructure endpoint classes.

        """
        return [Release, DocumentationRelease, PreVersion]


class Release(api.endpoint.API):
    """

    Run the project release workflow.

    """

    PATH = "/{name}/release"

    async def run(
            self,
            name: ProjectName,
            pinned: str | None = None,
            pre: bool | None = False,
            release: bool = True,
    ) -> None:
        """

        Run a project's release workflow.

        """
        project = project_for_name(name, pinned=pinned, pre=pre)
        project.releaser.run(release=release)


class DocumentationRelease(api.endpoint.API):
    """

    Rebuild and release the project documentation.

    """

    PATH = "/{name}/release-documentation"

    async def run(self, name: ProjectName) -> None:
        """

        Release only a project's documentation.

        """
        project = project_for_name(name)
        ReleaseDocumentation(project.releaser).release()


class PreVersion(api.endpoint.API):
    """

    Get the next pre-release version for a project.

    """

    PATH = "/{name}/pre-version"

    async def run(self, name: ProjectName) -> str | None:
        """

        Return the next pre-release version string, or None if already pre-release.

        """
        project = project_for_name(name)
        version = project.versions.next_pre
        if version is None:
            return None
        return str(version)
