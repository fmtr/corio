from __future__ import annotations

from functools import cached_property
from typing import TYPE_CHECKING

from corio import version
from corio.infra.repository import Repository
from corio.inherit import Inherit
from corio.iterator import ilist
from corio.path import PackagePaths, Path

if TYPE_CHECKING:
    from corio.infra.releaser import Releaser
    from corio.infra.stack import Stack


class InvalidPinnedVersion(Exception):
    """

    A pinned release version contains a pre-release suffix.

    """


class ProjectBase:
    """

    Shared project identity, repository, and version access.

    """

    def __init__(self, paths: PackagePaths, name: str | None = None, pinned: str | None = None, pre: bool = False) -> None:
        """

        Bind project paths and configure version selection

        """
        self.paths = paths
        self.name = paths.name if name is None else name
        self.versions = Versions(self, pinned=pinned, pre=pre)

    @cached_property
    def repo(self) -> Repository:
        """

        Return the git repository for the project

        """
        return Repository(self.paths.repo, project=self)

    @property
    def version(self) -> version.Version:
        """

        Return the project's current version

        """
        return self.versions.new

    @property
    def tag(self) -> str:
        """

        Return the current version as a v-prefixed tag

        """
        return f'v{self.version}'

    @cached_property
    def package(self) -> str:
        """

        Return the package name

        """
        return self.paths.name

    @cached_property
    def repo_name(self) -> str:
        """

        Return the owner-qualified repository name

        """
        return f"{self.paths.metadata.org_github}/{self.paths.name}"

    @cached_property
    def repo_url(self) -> str:
        """

        Return the repository web URL

        """
        return f"https://github.com/{self.repo_name}"

    @cached_property
    def repo_api_url(self) -> str:
        """

        Return the repository API URL

        """
        return f"https://api.github.com/repos/{self.repo_name}"

    @cached_property
    def name_components(self) -> list[str]:
        """

        Return the project name split on dots

        """
        return self.name.split('.')

    def join_name(self, sep: str) -> str:
        """

        Join the name components with the given separator

        """
        return sep.join(self.name_components)

    @cached_property
    def name_dash(self) -> str:
        """

        Return the name components joined with dashes

        """
        return self.join_name('-')


class Project(ProjectBase):
    """

    Represents a Python project with associated settings, runtime configuration, and paths.

    """

    def __init__(
        self,
        name=None,
        context='gex',
        channel: str = 'dev',
        extras: list[str] | None = None,
        pinned: str | None = None,
        pre: bool = False,
        path: Path | None = None,
    ) -> None:
        """

        Load project metadata from its package paths

        """
        paths = PackagePaths(path or PackagePaths.dev_repo / name)
        self.services = paths.metadata.services
        self.scripts = paths.metadata.scripts
        self.base = paths.metadata.base
        self.port = paths.metadata.port
        self.entrypoint = paths.metadata.entrypoint
        self.context = context
        self.channel = channel
        self.extras = extras or ['all']
        super().__init__(paths, name=name, pinned=pinned, pre=pre)

    @property
    def docs_port(self) -> int:
        """

        Return the documentation server port derived from the project port

        """
        return 8180 + self.port

    @cached_property
    def stacks(self) -> ilist[Stack]:
        """

        Return the project's container stacks

        """
        from corio.infra.stack import Production, Stack

        return ilist[Stack]([Production(self)])

    @cached_property
    def releaser(self) -> Releaser:
        """

        Return the project's release orchestrator

        """
        from corio.infra.releaser import Releaser

        return Releaser(self)

    @property
    def extras_str(self) -> str:
        """

        Return the extras as a comma-separated string

        """
        return ','.join(self.extras)

    @property
    def scripts_str(self) -> str:
        """

        Return the scripts joined as a shell chain

        """
        return ' && '.join(self.scripts)


class Versions(Inherit[ProjectBase]):
    """

    Version selection for a project, including pinning and pre-releases.

    """

    def __init__(self, project: ProjectBase, pinned: str | None = None, pre: bool | None = False) -> None:
        """

        Validate and store the optional pinned version

        """
        super().__init__(project)
        self.pre_next = pre
        self.pinned = None
        if pinned:
            self.pinned = version.Version.parse(pinned)
            if self.pinned.prerelease:
                raise InvalidPinnedVersion(
                    f'Pinned version "{pinned}" must be a regular semantic version without a pre-release suffix. '
                    "Set pre=True to create a pre-release."
                )

    def get(self) -> version.Version:
        """

        Return the version declared in project metadata

        """
        return self.paths.metadata.version_obj

    @property
    def new(self) -> version.Version:
        """

        Return the current declared version

        """
        return self.get()

    @property
    def pre_current(self) -> bool:
        """

        Return whether the current version is a pre-release

        """
        return bool(self.new.prerelease)

    @property
    def next_pre(self) -> version.Version | None:
        """

        Return the first pre-release after the current version, if not already pre-release

        """
        if self.pre_current:
            return None

        return self.new.bump_patch().replace(prerelease="alpha.0")

    @property
    def next(self) -> version.Version:
        """

        Return the next version to release, honoring pins and pre-release mode

        """
        if self.pinned:
            if self.pre_next is True:
                return self.pinned.replace(prerelease="alpha.0")
            if self.pre_next is None and self.pre_current:
                return self.pinned.replace(prerelease="alpha.0")
            return self.pinned

        if self.pre_current:
            if self.pre_next is False:
                return self.new.replace(prerelease=None)
            return self.new.bump_prerelease()

        if self.pre_next is True:
            return self.next_pre

        return self.new.bump_patch()
