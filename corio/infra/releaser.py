import build
import corio
import glob
import pygit2 as vcs
import shutil
import subprocess
import time
import twine.settings
from collections.abc import Callable
from python_on_whales.exceptions import DockerException as ContainerError
from functools import cached_property
from itertools import chain
from typing import Any
from mkdocs.__main__ import cli
from twine.commands.upload import upload as twine_upload

from corio.iterator import ilist

gh_deploy = cli.commands["gh-deploy"].callback
serve = cli.commands["serve"].callback

from corio import env as env
from corio import version
from corio import https as https
from corio.constants import Constants
from corio.infra.project import ProjectBase
from corio.inherit import Inherit
from corio.logs import logger, sanitize
from corio.path import Path
from corio.shell import arg, ex, val


class ReleaseTestsFailed(RuntimeError):
    """

    The project test suite failed during a release.

    """

    def __init__(self, code: int, output: str) -> None:
        """

        Store the failing exit code and captured output

        """
        self.code = code
        self.output = output
        super().__init__(f"Tests failed with exit code {code}.\n{output}")

class InvalidVersion(RuntimeError):
    """

    The project version is not a valid release version.

    """


class Releaser(Inherit[ProjectBase]):
    """

    Manages the release process for a project.

    The release process consists of two main phases:

    1. Repository operations:
       - Fetch latest changes from remote
       - Increment version numbers in relevant files

    2. Distribution and publishing:
       - Create GitHub release (for both public and private repositories)
       - Build Python packages (wheel and sdist)
       - Upload to package indexes (private registry always, PyPI if configured)

    """

    CLEANUP_GLOBS = (
        "{repo}/.tox",
        "{repo}/site",
        "{repo}/.pytest_cache",
        "{repo}/.coverage",
        "{repo}/.coverage.*",
        "{repo}/__pycache__",
        "{package}/**/__pycache__",
    )

    @property
    def corio_version(self) -> str:
        """

        Return the running corio version

        """
        return corio.get_version()

    project_urls: dict[str, str] | None = None
    is_public = False
    publishing = False

    @logger.instrument("Releasing {self.paths.name} using corio v{self.corio_version}...")
    def run(self, release: bool = True) -> None:
        """

        Execute the full release workflow, optionally publishing

        """

        from corio.infra.release_link import ReleaseLinkProject

        self.publishing = release
        self.check_tokens(release)
        self.repo.fetch()
        self.project_urls = None
        if release:
            self.project_urls = ReleaseLinkProject(self).prepare()

        self.increment()
        self.commit()
        self.repo.push()
        self.repo.fetch()

        if release:
            self.release()
            self.cleanup()

    def check_tokens(self, release: bool) -> None:
        """

        Check publishing credentials before touching the repository.

        """
        keys = []
        if release:
            keys.extend(target.TOKEN_KEY for target in self.releases if target.TOKEN_KEY)

        missing = [key for key in keys if not env.get(key, default="").strip()]
        if missing:
            names = ", ".join(missing)
            raise env.MissingEnvironmentVariable(f"Missing release credentials: {names}")

    @logger.instrument("Cleaning workspace after release...")
    def cleanup(self) -> None:
        """

        Remove release artifacts and caches from the workspace

        """
        patterns = (
            glob.iglob(
                pattern.format(repo=self.paths.repo, package=self.paths.path),
                recursive=True,
            )
            for pattern in self.CLEANUP_GLOBS
        )
        paths = chain.from_iterable(patterns)
        for match in paths:
            path = Path(match)
            logger.info(f"Removing release artifact: {path}")
            if path.is_dir():
                path.rmtree()
                continue
            path.unlink()

    @property
    def message(self) -> str:
        """

        Return the release commit message

        """
        return f"Release version {self.version}"

    @cached_property
    def main_ref(self) -> vcs.Reference:
        """

        Return the main branch reference

        """
        return self.repo.lookup_reference("refs/heads/main")

    @cached_property
    def parent_commit(self) -> vcs.Commit:
        """

        Return the commit at the tip of main

        """
        return self.main_ref.peel(vcs.Commit)

    @cached_property
    def index(self) -> vcs.Index:
        """

        Return an index seeded from main's HEAD tree

        """
        index = self.repo.index
        # Make sure we're building on main's HEAD (not whatever HEAD currently is).
        index.read_tree(self.parent_commit.tree)
        return index

    @logger.instrument("Applying version incrementors {self.repo.origin.url}...")
    def increment(self) -> None:
        """

        Apply incrementors, then stage their outputs if all succeed.

        """
        applied: list[Incrementor] = []
        paths: list[Path] = []

        try:
            for incrementor in self.incrementors:
                applied.append(incrementor)
                incrementor_paths = incrementor.apply()
                if not incrementor_paths:
                    continue
                if not isinstance(incrementor_paths, list):
                    incrementor_paths = [incrementor_paths]
                paths.extend(incrementor_paths)

            for path in paths:
                path = Path(path)
                rel = str(path.relative_to(self.paths.repo))
                if path.exists():
                    self.index.add(rel)
                    continue
                if rel in self.index:
                    self.index.remove(rel)

            self.index.write()
        except BaseException:
            self.rollback(applied)
            raise

    def rollback(self, incrementors: list[Incrementor]) -> None:
        for incrementor in reversed(incrementors):
            try:
                incrementor.rollback()
            except BaseException as exception:
                logger.error(f"Failed to roll back {incrementor.cls.__name__}: {exception}")

    @logger.instrument("Committing release changes {self.repo.origin.url}...")
    def commit(self) -> vcs.Oid:
        """

        Keep all publication branches on the single release history.

        """
        repo = self.repo
        parent = self.parent_commit.id
        tree = self.index.write_tree(repo)
        signature = repo.default_signature
        commit_id = repo.create_commit(None, signature, signature, self.message, tree, [parent])
        targets = {"main": commit_id, "pre": commit_id}
        if not self.versions.pre_current:
            targets.update(stable=commit_id, release=commit_id)
        else:
            previous = repo.get_most_recent_release_tag(include_pre=False)
            if previous:
                stable = repo.lookup_reference(f"refs/tags/{previous.tag}").peel(vcs.Commit).id
                if repo.merge_base(parent, stable) != stable:
                    raise RuntimeError(f"Stable tag {previous.tag} is not on main")
                targets.update(stable=stable, release=stable)
            elif any(ref in repo.references for ref in ("refs/heads/stable", "refs/remotes/origin/stable")):
                raise RuntimeError("Stable branch exists without a stable tag")
            elif "refs/heads/release" in repo.references:
                self.fast_forward("release", parent)

        with repo.transaction() as transaction:
            for name, target in targets.items():
                ref = f"refs/heads/{name}"
                transaction.lock_ref(ref)
                target = self.fast_forward(name, target)
                transaction.set_target(ref, target)
            repo.create_tag(self.tag, commit_id, vcs.GIT_OBJECT_COMMIT, signature, self.message)
        return commit_id

    def fast_forward(self, name: str, target: vcs.Oid) -> vcs.Oid:
        """

        Check both fetched and local tips. Never rewind a legacy alpha release.

        """
        repo = self.repo
        parent = self.parent_commit.id
        for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}"):
            if ref not in repo.references:
                continue
            tip = repo.lookup_reference(ref).peel(vcs.Commit).id
            if repo.merge_base(parent, tip) != tip:
                raise RuntimeError(f"{ref} has diverged from main")
            if repo.merge_base(target, tip) == tip:
                continue
            if name != "release":
                raise RuntimeError(f"Cannot rewind {ref}")
            target = tip
        return target

    @cached_property
    def path(self) -> Path:
        """

        Return the temporary distribution directory

        """
        return Path.temp() / f"{self.name}-dist"

    @cached_property
    def token(self) -> str:
        """

        Return the GitHub API token

        """
        return env.get(Constants.GITHUB_TOKEN_KEY)

    @property
    def should_build_image(self) -> bool:
        has_container_host = self.paths.metadata.container_host is not None
        is_dockerhub = self.paths.metadata.is_dockerhub
        return has_container_host or is_dockerhub

    @property
    def assets(self) -> dict[str, bytes]:
        return {}

    @cached_property
    def incrementors(self) -> ilist[Incrementor]:
        """

        Return the version incrementors applied during a release

        """
        from corio.infra.incrementor_pyproject import IncrementorPyproject

        return ilist[Incrementor](
            [
                IncrementorVersion(self),
                IncrementorPyproject(self),
                Tester(self),
                Builder(self),
                IncrementorHomeAssistantAddon(self),
                IncrementorChangelog(self),
            ]
        )

    @cached_property
    def packagers(self) -> list[Packager]:
        """

        Return the package builders

        """
        return [PackageWheel(self), PackageSourceDistribution(self)]

    @cached_property
    def releases(self) -> list[Release]:
        """

        Return the release targets, adding PyPI when configured

        """
        releases = [
            ReleaseGithub(self),
            ReleasePackageIndexPrivate(self),
            ReleaseDocumentation(self)

        ]

        if self.paths.metadata.is_dockerhub:
            releases.insert(0, ReleaseContainer(self))
        if self.paths.metadata.is_pypi:
            release = ReleasePackageIndexPublic(self)
            releases.append(release)

        return releases

    @cached_property
    def tester(self) -> Tester:
        """

        Return the project tester

        """
        return Tester(self)

    def release(self) -> None:
        """

        Run every release target

        """
        for release in self.releases:
            release.release()


    def package(self) -> None:
        """

        Build all packages into a fresh distribution directory

        """
        if not self.packagers:
            return

        if self.path.exists():
            logger.info(f"Package directory already exists: {self.path}. Will be removed.")
            shutil.rmtree(self.path)

        self.path.mkdir(parents=True)

        for packager in self.packagers:
            packager.package()


class Incrementor(Inherit[Releaser]):
    """

    Applies and rolls back one versioned file change during a release.

    """

    @property
    def cls(self) -> type[Incrementor]:
        """

        Return the concrete incrementor class

        """
        return self.__class__

    def apply(self) -> Path | list[Path] | None:
        raise NotImplementedError

    def rollback(self) -> None:
        pass


class IncrementorVersion(Incrementor):
    """

    Increments the project version in runtime metadata.

    """

    @cached_property
    def old(self) -> version.Version:
        """

        Return the version currently declared in metadata

        """
        return self.paths.metadata.version_obj

    @cached_property
    def has_old_tag(self) -> bool:
        """

        Return whether the current version already has a git tag

        """
        return self.old.tag in self.repo.tags.all

    @cached_property
    def pinned_tag(self) -> str | None:
        """

        Return the tag for the pinned version, if pinned

        """
        if not self.versions.pinned:
            return None
        return self.versions.next.tag

    @cached_property
    def pinned(self) -> version.Version | None:
        """

        Return the pinned next version, failing if its tag already exists

        """
        if not self.versions.pinned:
            return None

        new = self.versions.next

        if self.pinned_tag in self.repo.tags.all:
            raise RuntimeError(f'Pinned version tag already exists: "{self.pinned_tag}".')

        return new

    @cached_property
    def new(self) -> version.Version:
        """

        Return the version to release, reusing the old version if its tag is missing

        """
        new = self.pinned
        if new:
            return new

        if not self.has_old_tag:
            pre_next = self.versions.pre_next
            if pre_next is not None and self.versions.pre_current != pre_next:
                raise InvalidVersion(
                    f'Current version tag "{self.old.tag}" was not found. '
                    f'Pin the intended release version to proceed past the missing tag.'
                )
            logger.warning(
                f'Current version tag "{self.old.tag}" was not found. '
                f'Assuming previous release failed and reusing version "{self.old}".'
            )
            return self.old

        return self.versions.next

    @logger.instrument('Incrementing release version in-memory for "{self.paths.name}"...')
    def apply(self) -> Path | list[Path] | None:
        if self.old != self.new:
            logger.info(f'Incrementing runtime version {self.old} {Constants.ARROW_RIGHT} {self.new}...')

        self.paths.metadata.version = str(self.new)
        return None

    def rollback(self) -> None:
        self.paths.metadata.version = str(self.old)


class IncrementorHomeAssistantAddon(Incrementor):
    """

    Increments the Home Assistant add-on config version.

    """
    DESC = 'Home Assistant Add-On config file'

    @cached_property
    def path(self) -> Path:
        """

        Return the add-on config path

        """
        return self.paths.ha_addon_config

    @logger.instrument('Incrementing {self.DESC} version "{self.path}"...')
    def apply(self) -> Path | list[Path] | None:

        if not self.path.exists():
            logger.info(f"{self.DESC} not found: {self.path}. Skipping.")
            return None

        if self.versions.pre_current:
            logger.warning(f"Release is pre-release ({self.version.prerelease}). Skipping {self.DESC}.")
            return None

        data = self.path.read_yaml()
        data['version'] = str(self.version)
        self.path.write_yaml(data)
        return self.path


class IncrementorChangelogSymlink(Incrementor):
    """

    Points the changelog symlink at the versioned changelog file.

    """

    @property
    def src(self) -> Path:
        """

        Return the changelog symlink path

        """
        raise NotImplementedError

    @property
    def dest(self) -> Path:
        """

        Return the versioned changelog target

        """
        return self.paths.docs_changelog.with_stem(f'{self.version}')

    def apply(self) -> Path | list[Path] | None:
        if not self.dest.exists():
            logger.info(f"Symlink dest not found: {self.dest}. Skipping.")
            return None

        dest = self.dest.relative_to(self.paths.repo)

        self.src.unlink(missing_ok=True)
        self.src.symlink_to(dest)

        return self.src


class IncrementorChangelog(IncrementorChangelogSymlink):
    """

    Renames the changelog to its release version and relinks it.

    """
    DESC = 'Changelog'

    @property
    def src(self) -> Path:
        """

        Return the changelog symlink path

        """
        return self.paths.changelog


    @logger.instrument('Incrementing {self.DESC} "{self.path}"...')
    def apply(self) -> Path | list[Path] | None:
        path = self.paths.docs_changelog
        if not path.exists():
            logger.info(f"New changelog not found: {path}. Skipping.")
            return None

        if self.versions.pre_current:
            logger.warning(f"Release is pre-release ({self.version.prerelease}). Skipping {self.DESC}.")
            return None

        logger.info(f"Version tagging Changelog: {path} {Constants.ARROW_RIGHT} {self.dest}")
        path.rename(self.dest)

        paths = [path, self.dest, super().apply()]
        return paths


class Packager(Inherit[Releaser]):
    """

    Base class for packaging operations.

    """
    TYPE = None

    def package(self) -> None:
        """

        Build this distribution type and clean up build artifacts

        """
        builder = build.ProjectBuilder(str(self.paths.repo))
        with logger.span(f'Building {self.TYPE} distribution...'):
            path = builder.build(self.TYPE, str(self.path))
            if self.TYPE == 'wheel':
                # Release processes may use a restrictive umask; container builds run as a different user.
                Path(path).chmod(0o644)
            logger.info(f'Build complete: {path}')

        self.cleanup()

    def cleanup(self) -> None:
        """

        Remove build artifacts left in the repository

        """

        patterns = '*.egg-info', 'dist', 'build'

        with logger.span(f'Cleaning up after {self.TYPE} build...'):
            for pattern in patterns:
                for path in self.paths.repo.glob(pattern):
                    with logger.span(f'Removing {path}...'):
                        shutil.rmtree(path)


class PackageWheel(Packager):
    """
    
    Package as Python wheel.
    
    """
    TYPE = 'wheel'


class PackageSourceDistribution(Packager):
    """
    
    Package as source distribution.
    
    """
    TYPE = 'sdist'


class Release(Inherit[Releaser]):
    """
    
    Base class for release operations.
    
    """
    TOKEN_KEY: str | None = None

    def release(self) -> None:
        raise NotImplementedError


class ReleaseContainer(Release):
    """

    Publish the image built during preparation.

    """
    TOKEN_KEY = Constants.CONTAINER_INDEX_PUBLIC_TOKEN_KEY

    def release(self) -> None:
        from corio.infra.stack import Production
        self.stacks.cls[Production].push()


class ReleaseGithub(Release):
    """
    
    Release to GitHub.
    
    """

    TOKEN_KEY = Constants.GITHUB_TOKEN_KEY

    @cached_property
    def previous_version(self) -> version.Version | None:
        """

        Return the most recent released tag before this version

        """
        return self.repo.get_most_recent_release_tag(
            include_pre=self.versions.pre_current,
            before=self.version,
        )

    @property
    def previous_tag(self) -> str | None:
        """

        Return the previous release as a tag

        """
        if not self.previous_version:
            return None
        return self.previous_version.tag

    @property
    def url(self) -> str | None:
        """

        Return the GitHub compare URL between the previous and current tags

        """
        if not self.previous_tag:
            return None
        return f"{self.repo_url}/compare/{self.previous_tag}...{self.tag}"

    @property
    def body(self) -> str:
        """

        Return the changelog or a marker for a first release without one.

        This can happen for a pre-release because pre-releases do not require
        changelogs, and it also applies to the first release of a project.
        GitHub requires the release body to be a string when it is provided.

        """
        path_changelog = self.incrementors.cls[IncrementorChangelog].dest
        if path_changelog.exists():
            return path_changelog.read_text()
        if not self.previous_version:
            return "[No Previous Version]"
        return f'**Full Changelog**: [{self.previous_tag} {Constants.ARROW_RIGHT} {self.tag}]({self.url})'

    def release(self) -> None:
        """

        Create the GitHub release and upload its assets

        """
        data = self.create_release()
        logger.info(f"Release created: {data['html_url']} Changes: {self.url}")
        self.upload_assets(data)

    def create_release(self) -> dict:
        url = f"{self.repo_api_url}/releases"
        name = f"Release {self.tag}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
        }
        payload = {
            "tag_name": self.tag,
            "name": name,
            "body": self.body,
            "draft": False,
            "prerelease": self.versions.pre_current,
        }

        with logger.span(f'Creating release "{name}"...'):
            response = https.client.post(url, json=payload, headers=headers)

        response.raise_for_status()
        return response.json()

    def upload_assets(self, release: dict) -> None:
        if not self.assets:
            return

        upload_url = release["upload_url"].split("{", maxsplit=1)[0]
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/octet-stream",
        }

        for name, content in self.assets.items():
            with logger.span(f'Uploading release asset "{name}"...'):
                response = https.client.post(
                    upload_url,
                    params={"name": name},
                    content=content,
                    headers=headers,
                )
            response.raise_for_status()


class ReleasePackageIndex(Release):
    """
    
    Base class for package index releases.
    
    """
    
    TOKEN_KEY = None
    URL = None
    USERNAME = None
    NAME = None

    @cached_property
    def token(self) -> str:
        """

        Return the package index token

        """
        return env.get(self.TOKEN_KEY)

    @cached_property
    def settings(self) -> twine.settings.Settings:
        """

        Return the twine upload settings

        """
        return twine.settings.Settings(
            repository_name=self.NAME,
            repository_url=self.URL,
            username=self.USERNAME,
            password=self.token,
            non_interactive=True,
            verbose=True
        )

    def warn(self) -> None:
        """

        Emit any pre-upload warning; overridden by subclasses

        """
        pass

    def release(self) -> None:
        """

        Upload the built packages to the index

        """
        with logger.span(f'Uploading package to PyPI index ({self.URL}) as {self.USERNAME}...'):
            self.warn()
            twine_upload(self.settings, [f'{self.path}/*'])


class ReleasePackageIndexPrivate(ReleasePackageIndex):
    """
    
    Release to private package index.
    
    """
    TOKEN_KEY = Constants.PACKAGE_INDEX_PRIVATE_TOKEN_KEY
    URL = Constants.PACKAGE_INDEX_PRIVATE_URL
    USERNAME = Constants.ORG_NAME


class ReleasePackageIndexPublic(ReleasePackageIndex):
    """
    
    Release to public package index, namely PyPI.
    
    """
    TOKEN_KEY = Constants.PACKAGE_INDEX_PUBLIC_TOKEN_KEY
    URL = None
    USERNAME = '__token__'
    NAME = "pypi"

    def warn(self) -> None:
        """

        Warn that a public index upload is in progress

        """
        logger.error(f'Project "{self.paths.name}" is being pushed to a PUBLIC Package Index!')


class ReleaseDocumentation(Release):
    """

    Builds and deploys the project documentation site.

    """

    @property
    def data(self) -> dict[str, Any]:
        """

        Return the generated mkdocs configuration

        """
        import io

        from material.extensions.emoji import twemoji, to_svg

        return dict(
            config_file=io.StringIO(""),
            site_dir='site',
            docs_dir=str(self.paths.docs),

            site_name=self.paths.name,
            site_description=self.paths.metadata.description,
            repo_url=self.repo_url,
            repo_name=self.repo_name,
            theme={
                "name": "material",
                "features": [
                    "navigation.indexes",
                    "content.code.annotate",
                    "content.code.copy",
                ],
            },
            plugins=[
                "search",
                {"include_dir_to_nav": {"reverse_sort_file": True}},
                "mkdocs-nav-weight",
                {
                    "mkdocstrings": {
                        "handlers": {
                            "python": {
                                "options": {
                                    "show_source": True,
                                }
                            }
                        }
                    }
                },
            ],
            markdown_extensions=[
                "admonition",
                "attr_list",
                "md_in_html",
                "pymdownx.superfences",
                {"pymdownx.highlight": {"pygments_lang_class": True}},
                {"pymdownx.snippets": {"check_paths": True}},

                {"pymdownx.tabbed": {"alternate_style": True}},
                {"pymdownx.emoji": {"emoji_index": twemoji, "emoji_generator": to_svg}},
            ],
            exclude_docs="*.hidden.md\n**/*.hidden.md",
            extra={
                "version": {"provider": "mike"},
            },
        ) | self.paths.metadata.docs

    @property
    def message(self) -> str:
        """

        Return the documentation deploy commit message

        """
        return f"Release documentation version {self.version}"

    def deploy(self) -> Any:
        """

        Deploy the documentation site to the docs branch

        """
        result = gh_deploy(
            clean=True,
            message=self.message,
            remote_branch="docs",
            remote_name="origin",
            force=True,
            no_history=False,
            ignore_version=True,
            shell=False,
            **self.data
        )
        return result

    def serve(self, host: str = '0.0.0.0', port: int = 8180, livereload: bool = True) -> Any:
        """

        Serve the documentation locally for development

        """
        dev_addr = f"{host}:{port}"
        data = dict(self.data)
        data.pop("site_dir", None)
        from tempfile import NamedTemporaryFile

        import yaml

        # MkDocs reopens the config on rebuild. Keep it outside the repo,
        # but resolve relative paths from the project root, not the temp dir.
        data.pop('config_file')
        with NamedTemporaryFile(mode='w', suffix='.yml') as config, self.paths.repo.chdir:
            yaml.dump(data, config)
            config.flush()
            return serve(dev_addr=dev_addr, livereload=livereload, config_file=config.name, config_file_path='')

    def release(self) -> None:
        """

        Deploy documentation if the project has any

        """
        if not self.paths.docs.exists():
            logger.info(f"No documentation found at {self.paths.docs}. Skipping...")
            return

        with self.paths.repo.chdir:
            self.deploy()


class ResolutionStep(Incrementor):
    """

    Retry only dependency solver failures within a bounded window.

    """
    RESOLUTION_RETRY_TIMEOUT = 600
    RESOLUTION_RETRY_INTERVAL = 10
    RESOLUTION_MARKERS = (
        "No solution found when resolving dependencies",
        "No solution found when resolving `--with` dependencies",
    )

    def resolve[T](self, operation: Callable[[], T]) -> T:
        deadline = time.monotonic() + self.RESOLUTION_RETRY_TIMEOUT
        while True:
            try:
                return operation()
            except (ReleaseTestsFailed, ContainerError) as failure:
                if not any(marker in str(failure) for marker in self.RESOLUTION_MARKERS):
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise
                wait = min(self.RESOLUTION_RETRY_INTERVAL, remaining)
                logger.warning(f"Retrying {operation.__name__} after a dependency-resolution failure in {wait:g}s.")
                time.sleep(wait)


class Builder(ResolutionStep):
    """

    Prepare distributions and the optional container before staging release files.

    """

    def apply(self) -> None:
        from corio.infra.stack import Production

        if self.publishing or self.should_build_image:
            self.package()
        if self.should_build_image:
            self.resolve(self.stacks.cls[Production].build)


class Tester(ResolutionStep):
    """

    Runs the project tox test suite as part of a release.

    """
    TEST_FILENAME_PREFIX = "test_"
    TEST_FILENAME_SUFFIX = ".py"

    def apply(self) -> None:
        """

        Run the test suite; tests never modify release files

        """
        self.run()

    @cached_property
    def modules(self) -> list[str]:
        """

        Return the test modules discovered under the tests directory

        """
        if not self.paths.tests.exists():
            return []

        pattern = f"{self.TEST_FILENAME_PREFIX}*{self.TEST_FILENAME_SUFFIX}"
        test_packages = [
            path.name
            for path in sorted(self.paths.tests.iterdir())
            if path.is_dir() and any(path.rglob(pattern))
        ]
        flat_tests = [
            path.stem.removeprefix(self.TEST_FILENAME_PREFIX)
            for path in sorted(self.paths.tests.glob(pattern))
            if path.is_file()
        ]
        return sorted([*test_packages, *flat_tests])

    @cached_property
    def env_list(self) -> list[str]:
        """

        Return the tox environments declared in pyproject.toml

        """
        data = self.paths.pyproject_repo.read_toml()
        return list(data.get("tool", {}).get("tox", {}).get("env_list", []))

    def run_subprocess(self) -> int:
        """

        Run tox via uvx, logging output and raising on failure

        """
        expression = ex.uvx(
            --arg.with_ + val.tox_uv,
            val.tox,
            -arg.c + str(self.paths.pyproject_repo),
            --arg.root + str(self.paths.repo),
            --arg.workdir + self.paths.tox_workdir,
            val.run,
        )
        result = expression.run(
            check=False,
            cwd=self.paths.repo,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        output = result.stdout
        for line in output.splitlines():
            logger.info(sanitize(line))

        if result.returncode:
            raise ReleaseTestsFailed(result.returncode, sanitize(output))
        return result.returncode

    @logger.instrument('Running test suite for "{self.paths.name}"...')
    def run(self) -> bool:
        """

        Run the test suite, retrying dependency-resolution failures

        """
        if not self.modules:
            logger.warning(f'No tests found under "{self.paths.tests}". Skipping.')
            return True

        if not self.env_list:
            logger.warning(f'No tox envs found in "{self.paths.pyproject_repo}". Skipping.')
            return True

        code = self.resolve(self.run_subprocess)
        if code:
            logger.error(f"Test suite failed with exit code {code}.")
            raise ReleaseTestsFailed(code, "")
        logger.info("All test environments passed.")
        return True
