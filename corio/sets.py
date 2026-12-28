import asyncio
import inspect
from dataclasses import dataclass

from pydantic import ValidationError
from pydantic_settings import (
    BaseSettings,
    CliSettingsSource,
    DotEnvSettingsSource,
    EnvSettingsSource,
    PydanticBaseSettingsSource,
    YamlConfigSettingsSource,
)
from typing import Any, ClassVar, NoReturn, Self

from corio import Constants, dm, strings
from corio.function import ccp
from corio.iterator import strip_none
from corio.path import PackagePaths, Path
from corio.paths import paths


class YamlScriptConfigSettingsSource(YamlConfigSettingsSource):
    """

    Customer source for reading YAML *Script* (as opposed to plain YAML) configuration files.

    """

    def _read_file(self, file_path: Path) -> dict[str, Any]:
        """

        Use our own Path class to read YAML Script.

        """
        data = Path(file_path).read_yaml() or {}
        return data


@dataclass
class SubcommandResult:
    ran: bool
    result: Any = None


class SubCommand(dm.Base):
    """

    Base for models that dispatch CLI subcommands.

    """

    async def run(self) -> SubcommandResult:
        return await self.run_subs()

    async def run_subs(self) -> SubcommandResult:
        """

        Run the selected CLI subcommand, if any.

        """
        from pydantic_settings import get_subcommand

        command = get_subcommand(self, is_required=False, cli_exit_on_error=False)
        if not command:
            return SubcommandResult(ran=False)

        result = command.run()
        if inspect.isawaitable(result):
            result = await result

        result = self.exit(result)
        return SubcommandResult(ran=True, result=result)

    def launch(self) -> SubcommandResult:
        """

        Run this CLI model from a synchronous entrypoint.

        """
        return asyncio.run(self.run())

    def exit(self, result: Any) -> NoReturn:
        raise SystemExit(result)


class BaseCLI(BaseSettings, SubCommand):
    """

    Base settings class that reads configuration only from the CLI.

    """

    ENV_NESTED_DELIMITER: ClassVar = Constants.ENV_NESTED_DELIMITER

    @classmethod
    def launch_cli(cls) -> Any:
        """

        Report invalid settings as usage errors before dispatching commands.

        """
        try:
            settings = cls()
        except ValidationError as error:
            messages = []
            for detail in error.errors(include_input=False, include_context=False, include_url=False):
                location = '.'.join(map(str, detail['loc']))
                message = detail['msg'].removeprefix('Value error, ')
                messages.append(f'{location}: {message}' if location else message)
            parser = CliSettingsSource(cls, cli_parse_args=False).root_parser
            parser.error('\n'.join(messages))
        return settings.launch()

    @classmethod
    def settings_customise_sources(
            cls,
            settings_cls: type[BaseSettings],
            init_settings: PydanticBaseSettingsSource,
            env_settings: PydanticBaseSettingsSource,
            dotenv_settings: PydanticBaseSettingsSource,
            file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """

        Define priority and additional sources. Note: the earlier items have higher priority.

        """

        return tuple(strip_none(
            cls.get_init_source(settings_cls, init_settings),
            cls.get_cli_source(settings_cls),
            cls.get_env_source(settings_cls),
            cls.get_dotenv_source(settings_cls),
            cls.get_file_secret_source(settings_cls, file_secret_settings),
            cls.get_yaml_source(settings_cls),
        ))

    @classmethod
    def get_init_source(
            cls,
            settings_cls: type[BaseSettings],
            init_settings: PydanticBaseSettingsSource,
    ) -> PydanticBaseSettingsSource | None:
        """

        Get the settings source for values passed during initialization.

        """
        return None

    @classmethod
    def get_cli_source(
            cls,
            settings_cls: type[BaseSettings],
    ) -> PydanticBaseSettingsSource | None:
        """

        Get the command-line settings source.

        """
        cli_parse_args = cls.model_config.get('cli_parse_args')
        if cli_parse_args is None:
            cli_parse_args = False
        return CliSettingsSource(settings_cls, cli_parse_args=cli_parse_args)

    @classmethod
    def get_env_source(
            cls,
            settings_cls: type[BaseSettings],
    ) -> PydanticBaseSettingsSource | None:
        """

        Read settings from process environment variables.

        """
        source = EnvSettingsSource(
            settings_cls,
            env_prefix=cls.get_env_prefix(),
            env_nested_delimiter=cls.ENV_NESTED_DELIMITER,
        )
        return source

    @classmethod
    def get_env_prefix(cls) -> str:
        """

        Get environment variable prefix, which depends on whether the package is a namespace/singleton.

        """
        stem = strings.camel_to_snake(cls.__name__)
        prefix = f'{stem}{cls.ENV_NESTED_DELIMITER}'.upper()
        return prefix

    @classmethod
    def get_dotenv_source(
            cls,
            settings_cls: type[BaseSettings],
    ) -> PydanticBaseSettingsSource | None:
        """

        Get the dotenv settings source.

        """
        return None

    @classmethod
    def get_file_secret_source(
            cls,
            settings_cls: type[BaseSettings],
            file_secret_settings: PydanticBaseSettingsSource,
    ) -> PydanticBaseSettingsSource | None:
        """

        Get the file secret settings source.

        """
        return None

    @classmethod
    def get_yaml_source(
            cls,
            settings_cls: type[BaseSettings],
    ) -> PydanticBaseSettingsSource | None:
        """

        Get the YAML settings source.

        """
        return None


class Base(BaseCLI):
    """

    Settings base supporting init, CLI, environment, dotenv, and YAML sources.

    """

    paths: ClassVar = paths
    config: Path | None = None
    env: Path | None = None

    @classmethod
    def get_init_source(
            cls,
            settings_cls: type[BaseSettings],
            init_settings: PydanticBaseSettingsSource,
    ) -> PydanticBaseSettingsSource | None:
        """

        Enable values passed during initialization.

        """
        return init_settings

    @classmethod
    def get_dotenv_source(
            cls,
            settings_cls: type[BaseSettings],
    ) -> PydanticBaseSettingsSource | None:
        """

        Read settings from the configured dotenv file.

        """
        path = cls.find_env_file()
        if not path:
            return None
        return DotEnvSettingsSource(
            settings_cls,
            env_file=path,
            dotenv_filtering="only_existing",
            env_prefix=cls.get_env_prefix(),
            env_nested_delimiter=cls.ENV_NESTED_DELIMITER,
        )

    @classmethod
    def get_yaml_source(
            cls,
            settings_cls: type[BaseSettings],
    ) -> PydanticBaseSettingsSource | None:
        """

        Read settings from the configured YAML script file.

        """
        path = cls.find_yaml_file()
        if not path:
            return None
        return YamlScriptConfigSettingsSource(settings_cls, yaml_file=path)

    @classmethod
    def find_yaml_file(cls) -> Path:
        """

        Overridable find YAML config file method

        """

        class ConfigPathOverride(BaseCLI, cli_parse_args=True, cli_ignore_unknown_args=True):
            """

            Check if the YAML file location has been overridden. If so, we'll provide that location as the source.

            """
            config: Path | None = None

        config_override = ConfigPathOverride()
        if config_override.config:
            return config_override.config

        return cls.paths.settings

    @classmethod
    def find_env_file(cls) -> Path:
        """

        Find the overridden dotenv file, or default to the repository root/current working directory.

        """

        class EnvPathOverride(BaseCLI, cli_parse_args=True, cli_ignore_unknown_args=True):
            env: Path | None = None

        env_override = EnvPathOverride()
        if env_override.env:
            return env_override.env

        return cls.paths.env

    @classmethod
    def get_env_prefix(cls) -> str:
        """

        Get environment variable prefix, which depends on whether the package is a namespace/singleton.

        """
        stem = cls.paths.name

        prefix = f'{stem}{cls.ENV_NESTED_DELIMITER}'.upper()
        return prefix

    @property
    def version(self) -> str:
        """

        Read version from package metadata.

        """
        return self.paths.metadata.version

    @classmethod
    def subclass(cls, paths: PackagePaths) -> type[Self]:
        """

        Subclass this class with different class-level package paths.

        """
        package_paths=paths
        class Settings(cls, cli_parse_args=True):
            paths = package_paths

        return Settings

    @ccp
    def instance(cls) -> Self:
        """

        Typically a settings object has a single, global instance, that gets imported in many places.
        But defining it at the module level can lead to circular imports.
        Hence, we lazily init the global instance.

        """
        self=cls()
        return self