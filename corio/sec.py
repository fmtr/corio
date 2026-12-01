from __future__ import annotations

import os
import stat
from functools import cached_property
from pydantic import Field, model_validator
from pydantic_settings import CLI_SUPPRESS, CliSubCommand
from typing import ClassVar
from typing import Generator
from typing import TYPE_CHECKING

from corio import dm as dm
from corio import sets as sets
from corio.encrypt import Node
from corio.iterator import dedupe, flatten_tree
from corio.logs import logger
from corio.path import Path

if TYPE_CHECKING:
    from corio.encrypt import EncryptorValues, EncryptorValuesSelect

token_hex=None # FastAPI tries to import this?

RED_SUFFIX = '.red.yml'
BLACK_SUFFIX = '.black.yml'
ALL_NODES = ['*', '**/*']

class Definition(dm.Base):
    """

    Pair of lists of files - and the nodes to encrypt within those files

    """
    if TYPE_CHECKING:
        config: Cli | None
    else:
        config: object | None = Field(default=None, exclude=True, repr=False, description=CLI_SUPPRESS)
    files: list[str]
    nodes: list[str | Node] = Field(default_factory=list)

    @model_validator(mode="after")
    def cast_string_nodes(self):
        """

        Convert string node globs to complete-value nodes.

        """
        self.nodes = [
            Node(glob=node) if isinstance(node, str) else node
            for node in self.nodes or []
        ]
        return self

    @cached_property
    def encryptor(self) -> EncryptorValuesSelect:
        """

        Create encryptor with only the nodes specified

        """
        from corio.encrypt import EncryptorValuesSelect

        return EncryptorValuesSelect(nodes=self.nodes)

    def is_keys_values_aligned(self, black_robin: dict) -> bool:
        """

        Check if the keys that should be encrypted are encrypted, and vice versa, in the existing black on disk. If they aren't, we need to re-encrypt the file.

        """
        black_flat = flatten_tree(black_robin)

        for path, value in black_flat.items():
            is_key_encrypted = bool(self.encryptor.include(path))
            is_value_encrypted = self.encryptor.is_encrypted(value)
            if is_key_encrypted != is_value_encrypted:
                return False

        return True

    def encrypt(self, base: Path) -> Generator[Path, None, None]:
        """

        Iterate over the files specified in the definition, and encrypt them.

        """

        paths_red = []
        for path_red in self.files:
            paths_red += list(base.glob(f'{path_red}{RED_SUFFIX}'))

        paths_red = [path for path in paths_red if path.is_file() and not path.name.endswith('.black.yml')]

        for path_red in paths_red:
            path = self.encrypt_file(path_red)
            if path:
                yield path

    def encrypt_file(self, path_red: Path) -> Path | None:
        """

        For each file, check whether its contents, or the encrypted nodes lists, have changed since it was last encrypted - and re-encrypt if so.

        """

        red = path_red.read_data()
        black = self.encryptor.encrypt(red)
        red_robin = self.encryptor.decrypt(black)

        if red != red_robin:
            raise ValueError(f'Round-robin mismatch: {path_red}')

        name_raw = path_red.name.removesuffix(RED_SUFFIX)
        path_black = path_red.parent / f'{name_raw}{BLACK_SUFFIX}'

        if path_black.exists():
            black_robin = path_black.read_data()
            red_robin = self.encryptor.decrypt(black_robin)
            is_aligned = self.is_keys_values_aligned(black_robin)
            if red_robin == red and is_aligned:
                logger.info(f'No change: {path_black}')
                return None

        logger.info(f'Writing new black: {path_black}')
        path_black.write_yaml(black)
        return path_black


class Command(sets.SubCommand):
    """

    CLI subcommand base

    """
    if TYPE_CHECKING:
        config: Cli | None
    else:
        config: object | None = Field(default=None, exclude=True, repr=False, description=CLI_SUPPRESS)

    def is_black(self, path: Path) -> bool:
        """

        Is the current file a black file?

        """
        return path.name.endswith(BLACK_SUFFIX)

class Encrypt(Command):
    """

    Encrypt subcommand

    """
    delete: bool = True

    def delete_red(self, path_red: Path):
        """Delete a red file after its black counterpart has been verified."""
        if self.delete:
            path_red.unlink()

    async def run(self):
        """

        Encrypt files under the current directory using repo definitions

        """
        await self.run_subs()

        path_scope = Path.cwd()
        with logger.span(f'Encrypting secrets under "{path_scope}"...'):
            definitions_by_path = {}
            for definition in self.config.definitions:
                for path_red in self.get_paths(definition):
                    if path_red.is_file() and path_red.is_relative_to(path_scope):
                        # Later definitions explicitly override earlier ones.
                        definitions_by_path[path_red] = definition

            for path_red in path_scope.glob(f'**/*{RED_SUFFIX}'):
                if not path_red.is_file():
                    continue
                if path_red in definitions_by_path:
                    continue

                logger.warning(f'File not covered, all fields encrypted: {path_red}')
                # Globs miss root scalars; include the root to avoid plaintext black files.
                definitions_by_path[path_red] = Definition(
                    files=[],
                    nodes=[*ALL_NODES, Node(glob=None)],
                )

            for path_red, definition in definitions_by_path.items():
                self.process_file(path_red, definition)

    def get_paths(self, definition: Definition) -> list[Path]:
        """

        Get the source paths matched by a definition. Prefer an existing
        ``.red.yml`` source, but fall back to the matching raw file for its
        first encryption. Do not treat red or black files as raw sources, and
        deduplicate files matched by overlapping patterns.

        """
        paths = []
        for pattern in definition.files:
            paths_red = list(self.config.path_repo.glob(f'{pattern}{RED_SUFFIX}'))
            paths_raw = self.config.path_repo.glob(pattern)
            paths_raw = [
                path
                for path in paths_raw
                if not path.name.endswith((RED_SUFFIX, BLACK_SUFFIX))
                   and not (path.parent / f'{path.name}{RED_SUFFIX}').is_file()
            ]
            paths += paths_red + paths_raw

        paths = dedupe(paths)
        return paths

    def process_definition(self, definition: Definition) -> Generator[Path, None, None]:
        """

        Iterate over the files specified in the definition, and encrypt them.

        """

        paths_red = self.get_paths(definition)
        paths_red = [path for path in paths_red if path.is_file() and not self.is_black(path)]

        for path_red in paths_red:
            path = self.process_file(path_red, definition)
            if path:
                yield path

    def process_file(self, path_red: Path, definition: Definition) -> Path | None:
        """

        For each file, check whether its contents, or the encrypted nodes lists, have changed since it was last encrypted - and re-encrypt if so.

        """

        red = path_red.read_data()
        black = definition.encryptor.encrypt(red)
        red_robin = definition.encryptor.decrypt(black)

        if red != red_robin:
            raise ValueError(f'Round-robin mismatch: {path_red}')

        name_raw = path_red.name.removesuffix(RED_SUFFIX)
        path_black = path_red.parent / f'{name_raw}{BLACK_SUFFIX}'

        if path_black.exists():
            black_robin = path_black.read_data()
            red_robin = definition.encryptor.decrypt(black_robin)
            is_aligned = definition.is_keys_values_aligned(black_robin)
            if red_robin == red and is_aligned:
                logger.info(f'No change: {path_black}')
                self.delete_red(path_red)
                return None

        logger.info(f'Writing new black: {path_black}')
        path_black.write_yaml(black)
        self.delete_red(path_red)
        return path_black


class Decrypt(Command):
    """

    Decrypt subcommand

    """
    source: Path = Field(default_factory=Path.cwd)
    target: Path = Field(default_factory=Path.cwd)
    restore: bool = False
    force: bool = False
    preserve: bool = False

    def preserve_red(self, path_red: Path, path_black: Path):
        """Copy the black file's permissions and ownership to the red file."""
        if not self.preserve:
            return

        metadata = path_black.stat()
        path_red.chmod(stat.S_IMODE(metadata.st_mode))
        os.chown(path_red, metadata.st_uid, metadata.st_gid)

    async def run(self):
        """

        Decrypt every black file under source into the mirrored target tree.

        """
        await self.run_subs()

        with logger.span(f'Decrypting secrets from "{self.source}" to "{self.target}"...'):
            for path in self.get_paths():
                self.process_file(path)

    @cached_property
    def encryptor(self) -> EncryptorValues:
        """

        Decryption doesn't need definitions, so can use a generic values encryptor

        """
        from corio.encrypt import EncryptorValues

        return EncryptorValues()

    def get_paths(self):
        return [path for path in self.source.glob(f'**/*{BLACK_SUFFIX}') if path.is_file()]

    def process_file(self, path_black: Path) -> Path | None:
        black = path_black.read_data()
        red = self.encryptor.decrypt(black)

        relative_black = path_black.relative_to(self.source)
        name_raw = relative_black.name.removesuffix(BLACK_SUFFIX)
        name_target = name_raw if self.restore else f'{name_raw}{RED_SUFFIX}'
        relative_red = relative_black.parent / name_target
        path_red = self.target / relative_red
        path_red.parent.mkdirf()

        if path_red.exists() and not self.force:

            is_older = path_black.modified < path_red.modified
            if is_older:
                logger.info(f'Skipping {path_black}, as it is older than {path_red}')
                return

            red_robin = path_red.read_data()
            if red == red_robin:
                logger.info(f'No change: {path_red}')
                self.preserve_red(path_red, path_black)
                return

        logger.info(f'Writing new red: {path_red}')
        path_red.write_data(red)
        self.preserve_red(path_red, path_black)
        return path_red





class Cli(sets.Base):
    """

    Secrets encryptions definitions file in repo root

    """

    FILENAME: ClassVar[str] = '.secrets.yml'
    definitions: list[Definition] = Field(default_factory=list)
    encrypt: CliSubCommand[Encrypt]
    decrypt: CliSubCommand[Decrypt]

    def __init__(self, **kwargs):
        """

        Add self to all definitions and subcommands

        """
        super().__init__(**kwargs)

        for definition in self.definitions:
            definition.config = self

        for sub in self.encrypt, self.decrypt:
            if not sub:
                continue
            sub.config = self


    @classmethod
    def find_yaml_file(cls) -> Path | None:
        """
    
        Walk up the directory tree looking for cls.FILENAME
    
        """
        try:
            path = Path.cwd().find_up(cls.FILENAME)
        except FileNotFoundError:
            path = None
        return path

    @cached_property
    def path_repo(self) -> Path:
        """

        Path to repo root, where YAML file was found

        """
        return self.find_yaml_file().parent
