import pytest
import asyncio
import sys

from cached_classproperty import cached_classproperty

from corio.path import PackagePaths, Path
from corio.sets import Base


def make_package_paths(repo):
    paths = object.__new__(PackagePaths)
    paths.repo = repo
    paths.name = 'test'
    return paths


def make_settings(package_paths):
    class Settings(Base):
        paths = package_paths
        value: str | None = None

        @classmethod
        def get_yaml_source(cls, settings_cls):
            return None

    return Settings


def test_cached_classproperty_is_not_serialized_as_a_setting(tmp_path):
    settings_base = make_settings(make_package_paths(Path(tmp_path)))

    class Settings(settings_base):
        @cached_classproperty
        def label(cls) -> str:
            return cls.__name__

    settings = Settings(value='spruce')
    assert Settings.label == 'Settings'
    serialized = settings.model_dump()
    assert serialized['value'] == 'spruce'
    assert 'label' not in serialized


def test_settings_run_returns_when_no_subcommand(tmp_path, monkeypatch):
    settings = make_settings(make_package_paths(Path(tmp_path)))()
    monkeypatch.setattr("pydantic_settings.get_subcommand", lambda *args, **kwargs: None)

    result = asyncio.run(settings.run())

    assert result.ran is False


def test_settings_run_exits_with_sync_subcommand_result(tmp_path, monkeypatch):
    settings = make_settings(make_package_paths(Path(tmp_path)))()

    class Command:
        def run(self):
            return 3

    monkeypatch.setattr("pydantic_settings.get_subcommand", lambda *args, **kwargs: Command())

    with pytest.raises(SystemExit) as error:
        asyncio.run(settings.run())

    assert error.value.code == 3


def test_settings_run_exits_with_async_subcommand_result(tmp_path, monkeypatch):
    settings = make_settings(make_package_paths(Path(tmp_path)))()

    class Command:
        async def run(self):
            return 4

    monkeypatch.setattr("pydantic_settings.get_subcommand", lambda *args, **kwargs: Command())

    with pytest.raises(SystemExit) as error:
        asyncio.run(settings.run())

    assert error.value.code == 4


def test_init_value_overrides_environment_and_dotenv(tmp_path, monkeypatch):
    repo = Path(tmp_path)
    (repo / '.env').write_text('TEST__VALUE=plum\n')
    monkeypatch.setenv('TEST__VALUE', 'pear')
    settings = make_settings(make_package_paths(repo))

    assert settings().value == 'pear'
    assert settings(value='fig').value == 'fig'


def test_find_env_file_defaults_to_repo(tmp_path):
    repo = Path(tmp_path)
    paths = make_package_paths(repo)
    settings = make_settings(paths)

    assert settings.find_env_file() == repo / '.env'


def test_find_env_file_defaults_to_cwd_outside_repo(tmp_path):
    paths = make_package_paths(None)
    settings = make_settings(paths)

    with Path(tmp_path).chdir:
        assert settings.find_env_file() == Path(tmp_path) / '.env'


def test_dotenv_source_uses_default_repo_path(tmp_path):
    repo = Path(tmp_path)
    (repo / '.env').write_text('TEST__VALUE=from-dotenv\nUNRELATED=value\n')
    paths = make_package_paths(repo)
    settings = make_settings(paths)

    assert settings().value == 'from-dotenv'

def make_yaml_settings(package_paths, yaml_file):
    class Settings(Base):
        paths = package_paths
        value: str | None = None

        @classmethod
        def find_yaml_file(cls):
            return yaml_file

    return Settings


def test_yaml_source_reads_plain_yaml_file(tmp_path):
    repo = Path(tmp_path)
    config = repo / 'settings.yaml'
    config.write_text('value: quince\n')
    settings = make_yaml_settings(make_package_paths(repo), config)

    assert settings().value == 'quince'


def test_yaml_source_reads_yaml_script_expression(tmp_path):
    repo = Path(tmp_path)
    config = repo / 'settings.ys'
    config.write_text("!ys-0:\nfruit =: 'pear'\nsuffix =: 'plum'\nvalue:: \"$fruit $suffix\"\n")
    settings = make_yaml_settings(make_package_paths(repo), config)

    assert settings().value == 'pear plum'


def test_yaml_source_ignores_empty_file(tmp_path):
    repo = Path(tmp_path)
    config = repo / 'settings.yaml'
    config.write_text('')
    settings = make_yaml_settings(make_package_paths(repo), config)

    assert settings().value is None


def test_yaml_source_ignores_missing_file(tmp_path):
    repo = Path(tmp_path)
    settings = make_yaml_settings(make_package_paths(repo), repo / 'absent.yaml')

    assert settings().value is None


def test_yaml_source_is_skipped_without_a_path(tmp_path):
    class Settings(Base):
        paths = make_package_paths(Path(tmp_path))
        value: str | None = None

        @classmethod
        def find_yaml_file(cls):
            return None

    assert Settings.get_yaml_source(Settings) is None
    assert Settings().value is None


def test_dotenv_source_is_skipped_without_a_path(tmp_path):
    class Settings(Base):
        paths = make_package_paths(Path(tmp_path))
        value: str | None = None

        @classmethod
        def find_env_file(cls):
            return None

    assert Settings.get_dotenv_source(Settings) is None
    assert Settings().value is None


def test_find_yaml_file_defaults_to_package_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['prog'])
    paths = make_package_paths(Path(tmp_path))
    settings = make_settings(paths)

    assert settings.find_yaml_file() == paths.settings


def test_find_yaml_file_uses_cli_config_override(tmp_path, monkeypatch):
    override = Path(tmp_path) / 'chosen.yaml'
    monkeypatch.setattr(sys, 'argv', ['prog', '--config', str(override)])
    settings = make_settings(make_package_paths(Path(tmp_path)))

    assert settings.find_yaml_file() == override


def test_find_env_file_uses_cli_env_override(tmp_path, monkeypatch):
    override = Path(tmp_path) / 'chosen.env'
    monkeypatch.setattr(sys, 'argv', ['prog', '--env', str(override)])
    settings = make_settings(make_package_paths(Path(tmp_path)))

    assert settings.find_env_file() == override


def test_version_reads_package_metadata(tmp_path):
    repo = Path(tmp_path)
    (repo / 'pyproject.package.toml').write_text('[tool.corio.metadata]\nversion = "1.2.3"\n')
    paths = make_package_paths(repo)
    paths.path = repo
    settings = make_settings(paths)

    assert settings().version == '1.2.3'


def test_subclass_replaces_paths_and_enables_cli(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['prog'])
    paths = make_package_paths(Path(tmp_path))
    Derived = Base.subclass(paths)

    assert issubclass(Derived, Base)
    assert Derived.paths is paths
    assert Derived().config is None


def test_instance_is_cached_per_class(tmp_path):
    first_class = make_settings(make_package_paths(Path(tmp_path)))
    second_class = make_settings(make_package_paths(Path(tmp_path)))

    instance = first_class.instance
    assert isinstance(instance, first_class)
    assert first_class.instance is instance
    assert second_class.instance is not instance


def test_run_subs_returns_result_when_exit_returns(tmp_path, monkeypatch):
    class Quiet(make_settings(make_package_paths(Path(tmp_path)))):
        def exit(self, result):
            return result

    class Command:
        def run(self):
            return 5

    monkeypatch.setattr("pydantic_settings.get_subcommand", lambda *args, **kwargs: Command())

    result = asyncio.run(Quiet().run())

    assert result.ran is True
    assert result.result == 5
