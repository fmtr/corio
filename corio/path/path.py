from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import os
import shutil
import typing
from contextlib import contextmanager
from dataclasses import InitVar, dataclass, field
from functools import cached_property
from tempfile import gettempdir
from typing import Any, Callable, Self

from corio.constants import Constants
from corio.strings import join_natural

if typing.TYPE_CHECKING:
    from collections.abc import Iterator

    from corio.path.app import AppPaths
    from corio.path.search import Searchers
    from corio.version import Version


class Path(type(Path())):
    """

    Custom path object with additional read/write methods.

    """

    @classmethod
    def package(cls) -> Self:
        """

        Get path to originating module (e.g. directory containing .py file).

        """
        from corio.inspection import get_call_path

        path = get_call_path(offset=2).absolute().parent
        return path

    @classmethod
    def module(cls) -> Self:
        """

        Get path to originating module (i.e. .py file).

        """
        from corio.inspection import get_call_path

        path = get_call_path(offset=2).absolute()
        return path

    @classmethod
    def temp(cls) -> Self:
        """

        Get path to temporary directory.

        """
        return cls(gettempdir())

    @cached_property
    def search(self) -> Searchers:
        """

        Return search operations scoped to this path.

        """
        from corio.path.search import Searchers

        return Searchers(self)

    def write_json(self, obj) -> int:
        """

        Write the specified object to the path as a JSON string

        """
        from corio.jsn import to_json

        json_str = to_json(obj)
        return self.write_text(json_str, encoding=Constants.ENCODING)

    def read_json(self) -> Any:
        """

        Read JSON from the file and return as a Python object

        """
        from corio.jsn import from_json

        json_str = self.read_text(encoding=Constants.ENCODING)
        obj = from_json(json_str)
        return obj

    def write_yaml(self, obj) -> int:
        """

        Write the specified object to the path as a JSON string

        """
        from corio import yml

        yaml_str = yml.to_yaml(obj)
        return self.write_text(yaml_str, encoding=Constants.ENCODING)

    def read_yaml(self) -> Any:
        """

        Read YAML from the file and return as a Python object

        """
        from corio import yml

        yaml_str = self.read_text(encoding=Constants.ENCODING)
        obj = yml.from_yaml(yaml_str)
        return obj

    def write_toml(self, obj) -> int:
        """

        Write the specified object to the path as a TOML string.

        """
        from corio.toml import to_toml

        toml_str = to_toml(obj)
        return self.write_text(toml_str, encoding=Constants.ENCODING)

    def read_toml(self) -> Any:
        """

        Read TOML from the file and return as a Python object.

        """
        from corio.toml import from_toml

        toml_str = self.read_text(encoding=Constants.ENCODING)
        obj = from_toml(toml_str)
        return obj

    def read_env(self) -> dict[str, str]:
        """

        Read .env file

        """

        from dotenv import dotenv_values  # todo move to env.io

        data = dotenv_values(self)
        data = dict(data)
        return data

    def write_env(self, obj: dict[str, str]) -> None:
        """

        Write to .env file

        """
        from dotenv import set_key  # todo move to env.io

        self.write_text("")
        for key, value in obj.items():
            set_key(self, str(key), str(value), quote_mode="auto")

    def read_data(self) -> Any:
        """

        Read data inferring format from file extension.

        """
        read_data, write_data = self.get_serializers()
        return read_data()

    def write_data(self, obj: Any) -> int:
        """

        Write data inferring format from file extension.

        """

        read_data, write_data = self.get_serializers()
        return write_data(obj)

    def get_serializers(self) -> tuple[Callable, Callable]:
        """

        Get write/read methods for the file extension.

        """
        dotenv_name = ".env"
        if self.name == dotenv_name:
            suffix = dotenv_name
        else:
            suffix = self.suffix

        ext = suffix.lstrip(".")

        serializers = self.serializers.get(ext)

        if serializers is None:
            return self.serializers["txt"]

        return self.serializers[ext]

    @cached_property
    def serializers(self) -> dict[str, tuple[Callable, Callable]]:
        """

        Map file extensions to write/read methods.

        """
        return dict(
            json=(self.read_json, self.write_json),
            toml=(self.read_toml, self.write_toml),
            yaml=(self.read_yaml, self.write_yaml),
            yml=(self.read_yaml, self.write_yaml),
            env=(self.read_env, self.write_env),
            txt=(self.read_text, self.write_text),
        )

    def mkdirf(self) -> None:
        """

        Convenience method for creating directory with parents

        """
        return self.mkdir(parents=True, exist_ok=True)

    def rmtree(self) -> None:
        """

        Remove this directory tree.

        """
        return shutil.rmtree(self)

    def chown(self, user: str, recurse: bool = False) -> None:
        """

        Change owner for this path, optionally recursing into children.

        """

        import pwd

        owner = pwd.getpwnam(user)
        paths = [self]
        if recurse:
            paths += list(self.glob("**/*"))

        for path in paths:
            os.chown(path, owner.pw_uid, owner.pw_gid)

    def with_suffix(self, suffix: str) -> Self:
        """

        Pathlib doesn't add a dot prefix, but then errors if you don't provide one, which feels rather obnoxious.

        """
        if not suffix.startswith("."):
            suffix = f".{suffix}"
        return super().with_suffix(suffix)

    def get_conversion_path(self, suffix: str) -> Self:
        """

        Fetch the equivalent path for a different format in the standard conversion directory structure.
        .../xyz/filename.xyx -> ../abc/filename.abc

        """

        old_dir = self.parent.name

        if old_dir != self.suffix.removeprefix("."):
            raise ValueError(
                f"Expected parent directory '{old_dir}' to match file extension '{suffix}'"
            )

        new = self.parent.parent / suffix / f"{self.stem}.{suffix}"
        return new

    @property
    def exist(self) -> bool:
        """

        Exists as property

        """
        return super().exists()

    @classmethod
    def app(cls) -> AppPaths:
        """

        Convenience method for getting application paths

        """
        from corio.path.app import AppPaths

        return AppPaths()

    @property
    def type(self) -> Any:
        """

        Infer file type, extension, etc.

        """
        if not self.exists():
            return None
        from corio.path.type import guess

        kind = guess(str(self.absolute()))
        return kind

    @property
    def children(self) -> list[Self]:
        """

        Recursive children property

        """
        if not self.is_dir():
            return None
        return sorted(self.iterdir(), key=lambda x: x.is_dir(), reverse=True)

    def _timestamp_utc(self, ts: float) -> datetime:
        """

        Convert a timestamp to UTC datetime.

        """
        from datetime import datetime, timezone

        return datetime.fromtimestamp(ts, tz=timezone.utc)

    @property
    def accessed(self) -> datetime:
        """

        Access datetime.

        """
        return self._timestamp_utc(self.stat().st_atime)

    @property
    def modified(self) -> datetime:
        """

        Modified datetime.

        """
        return self._timestamp_utc(self.stat().st_mtime)

    @property
    def metadata_changed(self) -> datetime:
        """

        Metadata changed datetime.

        """
        return self._timestamp_utc(self.stat().st_ctime)

    @property
    def created(self) -> datetime | None:
        """

        Created datetime.

        """
        st = self.stat()
        if not hasattr(st, "st_birthtime"):
            return None
        return self._timestamp_utc(st.st_birthtime)

    @classmethod
    def __get_pydantic_core_schema__(cls, source: Any, handler: Any) -> Any:
        """

        Support Pydantic de/serialization and validation

        TODO: Ideally these would be a mixin in dm, but then we'd need Pydantic to use it. Split dm module into Pydantic depts and other utils and import from there.

        """
        from pydantic_core import core_schema

        input_schema = core_schema.union_schema([
            core_schema.is_instance_schema(cls),
            core_schema.str_schema(),
        ])
        return core_schema.no_info_after_validator_function(
            cls.__deserialize_pydantic__,
            input_schema,
            serialization=core_schema.plain_serializer_function_ser_schema(
                cls.__serialize_pydantic__
            ),
        )

    @classmethod
    def __serialize_pydantic__(cls, self) -> str:
        """

        Serialize to string

        """
        return str(self)

    @classmethod
    def __deserialize_pydantic__(cls, data: Any) -> Self:
        """

        Deserialize from string

        """
        if isinstance(data, cls):
            return data
        return cls(data)

    @property
    def chdir(self) -> Iterator[Path]:
        """

        Return change dir context manager

        """
        return chdir(self)

    def find_up(self, name: str) -> Self:
        """

        Walk up the directory tree looking for the file name

        """

        current = self

        while True:
            path = current / name
            if path.exists():
                return path

            parent = current.parent
            if parent == current:
                raise FileNotFoundError(
                    f'Could not find {name} in "{self}" or any parent directory'
                )

            current = parent


class FromCallerMixin:
    """

    Mixin exposing the caller's source path.

    """

    def from_caller(self) -> Path:
        """

        Return the directory of the calling module

        """
        from corio.inspection import get_call_path

        path = get_call_path(offset=3).parent
        return path


@dataclass
class Metadata:
    TABLE_PATH = ("tool", "corio", "metadata")

    path: Path
    paths: InitVar["PackagePaths"]

    version: str
    port: int | None = None
    entrypoint: str | None = None
    base: str = 'python'
    container_cli: str = 'podman'
    container_host: str | None = None
    description: str | None = None
    license: str = "Apache-2.0"
    license_files: list[str] = field(default_factory=list)

    org_singleton: str | None = None
    org_github: str = Constants.ORG_NAME
    org_friendly: str = Constants.ORG_NAME_FRIENDLY

    is_client: bool = False

    scripts: list[str] = field(default_factory=list)
    services: list[str] = field(default_factory=list)
    docs: dict = field(default_factory=dict)
    setup: dict = field(default_factory=dict)
    keywords: list[str] = field(default_factory=list)

    is_pypi: bool = False
    is_dockerhub: bool = False
    test_envs: bool = False
    test_pass_env: list[str] = field(default_factory=list)
    editables: list[str] = field(default_factory=list)

    @classmethod
    def read(cls, paths: "PackagePaths") -> Self:
        from corio.toml import get_table

        path = paths.pyproject
        data = path.read_data()
        metadata = get_table(data, cls.TABLE_PATH)
        if metadata is None:
            raise KeyError(
                f"Missing metadata table in {path}: {'.'.join(cls.TABLE_PATH)}"
            )

        self = cls(**metadata, path=path, paths=paths)
        return self

    def __post_init__(self, paths: "PackagePaths") -> None:
        self.paths = paths

    @cached_property
    def version_dev(self) -> str:
        """

        Return the development version for a repository checkout.

        """
        if not self.paths.is_dev:
            return self.version

        timestamp = self.paths.timestamp.strftime(
            Constants.DATETIME_SEMVER_BUILD_FORMAT
        )
        version = self.version_obj.bump_patch()
        version = version.replace(
            prerelease=Constants.DEVELOPMENT,
            build=timestamp,
        )
        return str(version)

    @property
    def version_obj(self) -> Version:
        """

        Return the declared version parsed into a version object

        """
        from corio.version import Version

        version = Version.parse(self.version)
        return version


class InvalidCorioRepoError(RuntimeError):
    """

    Raised when a path does not identify a valid Corio repository.

    """


class PackagePaths(FromCallerMixin):
    """

    Canonical paths for a package.

    """

    dev = os.getenv(Constants.FMTR_HOME_KEY, Path.home())
    dev = Path(dev)
    dev_repo = dev / Constants.DIR_NAME_REPO
    data_global = dev / Constants.DIR_NAME_DATA

    def __init__(self, path: Path | None = None) -> None:
        """

        Use calling module path as default path, if not otherwise specified.

        """

        self.timestamp: datetime = datetime.now(timezone.utc)
        data = PathsSearchData.from_caller(path or self.from_caller())

        self.path = data.path
        self.repo = data.repo
        self.name = data.name

    @cached_property
    def metadata(self) -> Metadata:
        """

        Package metadata

        """
        return Metadata.read(self)

    @property
    def pyproject(self) -> Path:
        """

        Path of package-local pyproject (typically symlinked to repo pyproject).

        """
        return self.path / Constants.FILENAME_PYPROJECT_PACKAGE

    @property
    def pyproject_repo(self) -> Path:
        """

        Path of repository pyproject.

        """
        return self.repo / Constants.FILENAME_PYPROJECT

    @cached_property
    def tox_workdir(self) -> Path:
        """

        Cache tox environments per checkout outside temporary-file cleanup.

        """
        from corio import env, hash

        cache = env.get_path("XDG_CACHE_HOME", default="")
        if not cache.is_absolute():
            cache = Path.home() / ".cache"
        repo_id = hash.get_hash_int(str(self.repo.resolve()))
        return cache / "corio" / "tox" / self.name / f"{repo_id:016x}"

    @property
    def is_dev(self) -> bool:
        """

        Is the package from a development or editable installation?

        """
        return self.repo is not None

    @property
    def data(self) -> Path:
        """

        Path of project-specific data directory.

        """
        if self.is_dev:
            return self.dev_repo / self.name / Constants.DIR_NAME_DATA

        data = Path.home() / f".{self.name}"
        data.mkdirf()
        return data

    @property
    def cache(self) -> Path:
        """

        Path of cache directory.

        """

        return self.data / Constants.DIR_NAME_CACHE

    @property
    def artifact(self) -> Path:
        """

        Path of project-specific artifact directory

        """

        return self.data / Constants.DIR_NAME_ARTIFACT

    @property
    def source(self) -> Path:
        """

        Path of project-specific source directory

        """

        return self.data / Constants.DIR_NAME_SOURCE

    @property
    def settings(self) -> Path:
        """

        Path of settings file.

        """
        return self.data / Constants.FILENAME_CONFIG

    @property
    def env(self) -> Path:
        """

        Path of dotenv file.

        """
        root = self.repo or Path.cwd()
        return root / '.env'

    @property
    def hf(self) -> Path:
        """

        Path of HuggingFace directory

        """
        return self.artifact / Constants.DIR_NAME_HF

    @property
    def docs(self) -> Path:
        """

        Path of docs directory

        """
        return self.repo / Constants.DOCS_DIR

    @property
    def docs_config(self) -> Path:
        """

        Path of docs config file

        """
        return self.repo / Constants.DOCS_CONFIG_FILENAME

    @property
    def ha_config(self) -> Path:
        """

        Path of Home Assistant config file

        """
        return self.repo / "ha" / "config.yaml"

    @property
    def ha_addon(self) -> Path:
        """

        Path of Home Assistant add-on

        """
        return self.repo / "ha" / "addon"

    @property
    def ha_addon_changelog(self) -> Path:
        """

        Path of Home Assistant add-on changelog

        """
        return self.ha_addon / "CHANGELOG.md"

    @property
    def ha_addon_config(self) -> Path:
        """

        Path of Home Assistant add-on config file

        """
        return self.ha_addon / "config.yaml"

    @property
    def changelog(self) -> Path:
        """

        Path of repo changelog

        """
        return self.repo / "CHANGELOG.md"

    @property
    def docs_changelog(self) -> Path:
        """

        Path of docs latest changelog

        """
        return self.docs / "changelog" / "changelog.md"

    @property
    def readme(self) -> Path:
        """

        Path of the README file.

        """
        return self.repo / "README.md"

    @property
    def license(self) -> Path:
        """

        Path of the LICENSE file.

        """
        return self.repo / "LICENSE"

    @property
    def entrypoint(self) -> Path:
        """

        Path of base entrypoint module.

        """
        return self.path / Constants.ENTRYPOINT_FILE

    @property
    def entrypoints(self) -> Path:
        """

        Path of entrypoints sub-package.

        """
        return self.path / Constants.ENTRYPOINTS_DIR

    @property
    def assets(self) -> Path:
        """

        Path of package assets shipped with the distribution.

        """
        return self.path / "assets"

    @property
    def scripts(self) -> Path:
        """

        Paths of shell scripts

        """

        return self.repo / Constants.SCRIPTS_DIR

    @property
    def tests(self) -> Path:
        """

        Path of package tests.

        """
        return self.path / "tests"

    def __repr__(self) -> str:
        """

        Show base path in repr.

        """
        return f'{self.__class__.__name__}("{self.path}")'


@contextmanager
def chdir(path: Path) -> Iterator[Path]:
    """

    Set CWD temporarily using a context manager

    """
    prev = Path.cwd()
    os.chdir(path)
    try:
        yield Path.cwd()
    finally:
        os.chdir(prev)


root = Path("/")


@dataclass
class PathsSearchData:
    """

    Finds the package directory relative to a repository or site-packages root.

    Package markers are supported only directly beneath the root, matching the
    flat package layout used by Corio projects.

    """

    path: Path
    repo: Path | None
    name: str
    @classmethod
    def from_caller(cls, path_caller: Path) -> Self:
        """

        Find package/repo context from an arbitrary caller path.

        """
        if (path_caller / Constants.FILENAME_PYPROJECT).exists():
            path_package = cls.find_package(path_caller)
            repo = path_caller
        else:
            try:
                path_package_marker = path_caller.find_up(
                    Constants.FILENAME_PYPROJECT_PACKAGE
                )
            except FileNotFoundError as error:
                msg = (
                    f'Could not find a Corio package marker '
                    f'{Constants.FILENAME_PYPROJECT_PACKAGE!r} in "{path_caller}" or any parent directory.'
                )
                raise InvalidCorioRepoError(msg) from error
            path_package = path_package_marker.parent
            repo = cls.find_repo(path_package_marker)

        self = cls(path=path_package, repo=repo, name=path_package.name)
        return self

    @classmethod
    def find_package(cls, path_repo: Path) -> Path:
        """

        Find the flat package directory, given a site/repo root.

        """
        targets = list(path_repo.glob(f"*/{Constants.FILENAME_PYPROJECT_PACKAGE}"))
        packages = sorted({target.parent for target in targets})

        if len(packages) != 1:
            msg = f"Expected exactly 1 package marker {Constants.FILENAME_PYPROJECT_PACKAGE!r} under {path_repo}, found {len(packages)}: {join_natural(targets)}"
            raise InvalidCorioRepoError(msg)

        path_package = next(iter(packages))
        return path_package

    @classmethod
    def find_repo(cls, path: Path) -> Path | None:
        """

        Resolve the repository root from a package marker symlink.

        In dev installs, ``pyproject.package.toml`` is expected to be a symlink to
        the repo ``pyproject.toml``; resolving the link and taking ``.parent`` gives
        the repo root. If the marker is not a symlink, treat it as a regular
        site-packages install and return ``None``.

        """
        if not path.is_symlink():
            return None

        return path.resolve().parent
