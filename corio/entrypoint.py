from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic_settings import CliSubCommand

from corio import dm
from corio import sets
from corio.path import PackagePaths, Path

if TYPE_CHECKING:
    from corio.infra.project import Project


def project_for_path(
        path: str | Path,
        *,
        name: str | None = None,
        pinned: str | None = None,
        pre: bool = False,
) -> Project:
    from corio.infra.project import Project

    path = Path(path)
    if (path / "pyproject.toml").is_file():
        return Project(name, pinned=pinned, pre=pre, path=path)

    from corio.infra.project_berry import ProjectBerry

    return ProjectBerry(path, pinned=pinned, pre=pre)


class DocServe(dm.Base):
    """

    Serve the project documentation locally.

    """

    def run(self) -> int:
        from corio.infra.releaser import ReleaseDocumentation

        path_repo = Path.cwd()
        project = project_for_path(path_repo, name=path_repo.name)
        release = ReleaseDocumentation(project.releaser)

        with project.paths.repo.chdir:
            return release.serve(
                host="0.0.0.0",
                port=project.docs_port,
            )


class Docs(sets.SubCommand):
    serve: CliSubCommand[DocServe]


class Pyproject(dm.Base):
    """

    Apply release version increments to pyproject files.

    """

    def run(self) -> int:
        from corio.infra.incrementor_pyproject import IncrementorPyproject
        from corio.infra.project import Project
        from corio.path import PackagePaths, Path

        paths = PackagePaths(Path.cwd())
        project = Project(paths.name, path=paths.repo)
        project.versions.pinned = project.versions.new
        IncrementorPyproject(project.releaser).apply()
        return 0


class EpTest(dm.Base):
    """

    Smoke-test entrypoint wiring.

    """

    def run(self) -> None:
        print("Ran test entrypoint.")


class Test(dm.Base):
    """

    Run a project's tox test environments.

    """

    name: str = Path.cwd().name

    def run(self) -> int:
        from corio.infra.project import Project

        project = Project(self.name)
        is_passed = project.releaser.tester.run()
        return int(not is_passed)


class ShellDebug(dm.Base):
    """

    Open a debug shell for a failed shell command.

    """

    def run(self) -> None:
        from corio import debug

        return debug.debug_shell()


class CacheHfh(dm.Base):
    """

    Cache configured Hugging Face repositories.

    """

    def run(self) -> None:
        import corio

        return corio.hfh.main()


class InfraApi(dm.Base):
    """

    Launch the infrastructure metadata API.

    """

    def run(self) -> None:
        from corio.infra.api import Api

        return Api.launch_async()


class Release(dm.Base):
    """

    Run the release workflow for a project.

    """

    name: str
    pinned: str | None = None
    pre: bool | None = None
    release: bool = True

    def run(self) -> None:
        path = PackagePaths.dev_repo / self.name
        project = project_for_path(
            path,
            name=self.name,
            pinned=self.pinned,
            pre=self.pre,
        )
        project.releaser.run(release=self.release)


class Infra(sets.SubCommand):
    api: CliSubCommand[InfraApi]
    release: CliSubCommand[Release]


class InstallYamlscript(dm.Base):
    """

    Install the yamlscript runner.

    """

    def run(self) -> None:
        from corio import yml

        return yml.install()


class RemoteDebugTest(dm.Base):
    """

    Test the remote debugger connection.

    """

    def run(self) -> None:
        from corio import debug

        return debug.trace(is_debug=True)


class Cli(sets.Base, cli_parse_args=True):
    docs: CliSubCommand[Docs]
    pyproject: CliSubCommand[Pyproject]
    test: CliSubCommand[Test]
    ep_test: CliSubCommand[EpTest]
    shell_debug: CliSubCommand[ShellDebug]
    cache_hfh: CliSubCommand[CacheHfh]
    infra: CliSubCommand[Infra]
    install_yamlscript: CliSubCommand[InstallYamlscript]
    remote_debug_test: CliSubCommand[RemoteDebugTest]


def main() -> None:
    Cli.launch_cli()


if __name__ == "__main__":
    main()
