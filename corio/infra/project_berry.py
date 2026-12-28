from __future__ import annotations

import socket
from functools import cached_property

from corio.infra.project import ProjectBase
from corio.path import Path

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from corio.infra.releaser_berry import ReleaserBerry
from tappack.constants import FileName
from tappack.dm import manifest


class BerryPaths:
    """

    Resolved paths for a Tappack Berry project.

    """

    def __init__(self, repo: Path) -> None:
        """

        Locate the single Berry manifest under the repository

        """
        self.repo = Path(repo).resolve()
        manifests = sorted(self.repo.rglob(FileName.MANIFEST), key=str)
        if not manifests:
            raise ValueError(f'Berry project has no "{FileName.MANIFEST}" in {self.repo}.')
        if len(manifests) > 1:
            paths = ", ".join(str(path) for path in manifests)
            raise ValueError(f'Berry project has multiple manifests: {paths}.')

        self.manifest_path = manifests[0]
        self.path = self.manifest_path.parent
        self.manifest = manifest.Manifest.in_directory(self.path)
        self.metadata = self.manifest.metadata
        self.name = self.repo.name
        self.docs = self.repo / "docs"
        self.changelog = self.repo / "CHANGELOG.md"
        self.docs_changelog = self.docs / "changelog" / "changelog.md"
        self.tests = self.path / "tests"

    @property
    def package_name(self) -> str:
        """

        Return the manifest package name, falling back to the repository name

        """
        return self.manifest.name or self.name


class ProjectBerry(ProjectBase):
    """

    A Tappack Berry project driven by a manifest instead of pyproject.toml.

    """

    def __init__(
        self,
        path: Path,
        pinned: str | None = None,
        pre: bool | None = False,
    ) -> None:
        """

        Load the Berry paths for the project repository

        """
        paths = BerryPaths(path)
        paths.metadata.version_obj
        super().__init__(paths, pinned=pinned, pre=pre)

    @cached_property
    def docs_port(self) -> int:
        """

        Return a free port for documentation serving

        """
        with socket.socket() as server_socket:
            server_socket.bind(("0.0.0.0", 0))
            return server_socket.getsockname()[1]

    @cached_property
    def package(self) -> str:
        """

        Return the Berry package name

        """
        return self.paths.package_name

    @cached_property
    def releaser(self) -> ReleaserBerry:
        """

        Return the Berry release orchestrator

        """
        from corio.infra.releaser_berry import ReleaserBerry

        return ReleaserBerry(self)
