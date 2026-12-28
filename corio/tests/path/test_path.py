import pathlib
import pytest
from datetime import timezone

from corio import path


@pytest.mark.parametrize(
    'args',
    [
        ['/', 'opt', 'data'],
        ['dir', 'data'],
    ]
)
def test_path_args(args):
    expected = str(pathlib.Path(*args))
    actual = str(path.Path(*args))
    assert actual == expected


def test_package_paths_rejects_invalid_repository(tmp_path):
    path.Path(tmp_path / "pyproject.toml").write_text("")

    with pytest.raises(path.InvalidCorioRepoError):
        path.PackagePaths(path.Path(tmp_path))


def test_package_paths_rejects_missing_package_marker(tmp_path):
    with pytest.raises(path.InvalidCorioRepoError):
        path.PackagePaths(path.Path(tmp_path))


def test_path_module():
    """



    """
    expected = path.Path(__file__).absolute()
    expected_from_fmtr_home = path.PackagePaths.dev / expected.relative_to(path.Path.home())
    actual = path.Path.module()
    assert actual in (expected, expected_from_fmtr_home)


def test_path_package():
    """



    """
    expected = path.Path(__file__).absolute().parent
    expected_from_fmtr_home = path.PackagePaths.dev / expected.relative_to(path.Path.home())
    actual = path.Path.package()
    assert actual in (expected, expected_from_fmtr_home)


def test_read_write_data_uses_extension_and_txt_fallback(tmp_path):
    path_json = path.Path(tmp_path / "data.json")
    data = {"a": 1}
    path_json.write_data(data)
    assert path_json.read_data() == data

    path_txt = path.Path(tmp_path / "notes.unknown")
    path_txt.write_data("hello")
    assert path_txt.read_data() == "hello"


def test_with_suffix_and_get_conversion_path(tmp_path):
    path_file = path.Path(tmp_path / "yaml" / "settings.yaml")
    path_file.parent.mkdir(parents=True)
    path_file.write_text("a: 1")

    assert path_file.with_suffix("json").name == "settings.json"
    assert path_file.get_conversion_path("json") == path.Path(tmp_path / "json" / "settings.json")

    path_invalid = path.Path(tmp_path / "configs" / "settings.yaml")
    path_invalid.parent.mkdir(parents=True)
    path_invalid.write_text("a: 1")
    with pytest.raises(ValueError):
        path_invalid.get_conversion_path("json")


def test_mkdirf_exist_children_and_timestamps(tmp_path):
    path_dir = path.Path(tmp_path / "a" / "b")
    path_dir.mkdirf()
    assert path_dir.exist is True

    path_subdir = path.Path(path_dir / "subdir")
    path_subdir.mkdir()
    path_file = path.Path(path_dir / "f.txt")
    path_file.write_text("x")

    children = path_dir.children
    assert children[0] == path_subdir
    assert children[1] == path_file
    assert path_file.children is None

    assert path_file.accessed.tzinfo == timezone.utc
    assert path_file.modified.tzinfo == timezone.utc
    assert path_file.metadata_changed.tzinfo == timezone.utc
    if path_file.created is not None:
        assert path_file.created.tzinfo == timezone.utc


def test_rmtree(tmp_path):
    path_dir = path.Path(tmp_path / "tree")
    path_dir.mkdirf()
    path.Path(path_dir / "child.txt").write_text("x")

    path_dir.rmtree()

    assert not path_dir.exists()


def test_chown_can_recurse(tmp_path, monkeypatch):
    import pwd
    import corio.path.path as path_mod

    path_root = path.Path(tmp_path / "secret")
    path_root.mkdir(parents=True)
    path_child = path.Path(path_root / "child.txt")
    path_child.write_text("x")

    chown_calls = []

    def _chown(path_obj, uid, gid):
        chown_calls.append((path.Path(path_obj), uid, gid))

    class _User:
        pw_uid = 1001
        pw_gid = 1002

    monkeypatch.setattr(pwd, "getpwnam", lambda _user: _User())
    monkeypatch.setattr(path_mod.os, "chown", _chown)

    path_root.chown("foo", recurse=True)

    assert chown_calls == [
        (path_root, 1001, 1002),
        (path_child, 1001, 1002),
    ]


def test_find_up_and_chdir(tmp_path):
    path_root = path.Path(tmp_path / "root")
    path_leaf = path.Path(path_root / "x" / "y")
    path_leaf.mkdir(parents=True)
    marker = path_root / "pyproject.toml"
    marker.write_text("[tool.corio]\n")

    found = path_leaf.find_up("pyproject.toml")
    assert found == marker

    with pytest.raises(FileNotFoundError):
        path_leaf.find_up("missing.file")

    cwd_before = path.Path.cwd()
    with path_root.chdir as cwd_inside:
        assert cwd_inside == path_root
        assert path.Path.cwd() == path_root
    assert path.Path.cwd() == cwd_before


def test_package_paths_is_dev_uses_repository_discovery(tmp_path):
    repo = path.Path(tmp_path / "repo")
    package = repo / "corio"
    package.mkdir(parents=True)
    path_pyproject = repo / "pyproject.toml"
    path_pyproject.write_text("[project]\nname = 'corio'\n")
    (package / "pyproject.package.toml").symlink_to(path_pyproject)

    dev_paths = path.PackagePaths(package)
    assert dev_paths.is_dev is True

    installed_package = path.Path(tmp_path / "site-packages" / "corio")
    installed_package.mkdir(parents=True)
    (installed_package / "pyproject.package.toml").write_text("[project]\n")

    installed_paths = path.PackagePaths(installed_package)
    assert installed_paths.is_dev is False


def test_tox_workdir_is_cached_per_checkout(tmp_path, monkeypatch):
    cache = tmp_path / 'cache'
    monkeypatch.setenv('XDG_CACHE_HOME', str(cache))
    repo_a = path.Path(tmp_path / "checkout-a")
    package_a = repo_a / "sample"
    package_a.mkdir(parents=True)
    (repo_a / "pyproject.toml").write_text("[project]\nname = 'sample'\n", encoding="utf-8")
    (package_a / "pyproject.package.toml").symlink_to(repo_a / "pyproject.toml")

    repo_b = path.Path(tmp_path / "checkout-b")
    package_b = repo_b / "sample"
    package_b.mkdir(parents=True)
    (repo_b / "pyproject.toml").write_text("[project]\nname = 'sample'\n", encoding="utf-8")
    (package_b / "pyproject.package.toml").symlink_to(repo_b / "pyproject.toml")

    paths_a = path.PackagePaths(package_a)
    paths_b = path.PackagePaths(package_b)

    assert paths_a.tox_workdir.parent == cache / 'corio' / 'tox' / 'sample'
    assert not paths_a.tox_workdir.is_relative_to(repo_a)
    assert paths_a.tox_workdir == path.PackagePaths(package_a).tox_workdir
    assert paths_a.tox_workdir != paths_b.tox_workdir


@pytest.mark.parametrize('value', [None, '', 'relative'])
def test_tox_workdir_defaults_to_home_cache(monkeypatch, value):
    if value is None:
        monkeypatch.delenv('XDG_CACHE_HOME', raising=False)
    else:
        monkeypatch.setenv('XDG_CACHE_HOME', value)
    paths = path.PackagePaths()
    assert paths.tox_workdir.parent == path.Path.home() / '.cache' / 'corio' / 'tox' / paths.name


def test_package_metadata_reads_editables(tmp_path):
    package = path.Path(tmp_path / "corio")
    package.mkdir()
    (package / "pyproject.package.toml").write_text(
        '[tool.corio.metadata]\nversion = "1.2.3"\neditables = ["corio", "editable_a"]\n',
        encoding="utf-8",
    )

    assert path.PackagePaths(package).metadata.editables == ["corio", "editable_a"]


def test_package_metadata_reads_container_cli_and_host(tmp_path):
    package = path.Path(tmp_path / "corio")
    package.mkdir()
    (package / "pyproject.package.toml").write_text(
        '[tool.corio.metadata]\nversion = "1.2.3"\ncontainer_cli = "docker"\n'
        'container_host = "ssh://ed@ai.ia.fmtr.dev"\n',
        encoding="utf-8",
    )

    metadata = path.PackagePaths(package).metadata

    assert metadata.container_cli == "docker"
    assert metadata.container_host == "ssh://ed@ai.ia.fmtr.dev"


def test_package_metadata_defaults_editables_to_empty(tmp_path):
    package = path.Path(tmp_path / "corio")
    package.mkdir()
    (package / "pyproject.package.toml").write_text(
        '[tool.corio.metadata]\nversion = "1.2.3"\n',
        encoding="utf-8",
    )

    metadata = path.PackagePaths(package).metadata

    assert metadata.editables == []
    assert metadata.container_cli == "podman"
    assert metadata.container_host is None


def test_package_paths_production_data_uses_hidden_home_directory(tmp_path, monkeypatch):
    import corio.path.path as path_mod

    home = path.Path(tmp_path / "home")
    monkeypatch.setattr(path_mod.Path, "home", classmethod(lambda _cls: home))

    package = path.Path(tmp_path / "site-packages" / "sampleapp")
    package.mkdir(parents=True)
    (package / "pyproject.package.toml").write_text("[project]\n")

    paths = path.PackagePaths(package)

    expected = home / ".sampleapp"
    assert paths.is_dev is False
    assert paths.data == expected
    assert expected.is_dir()
    assert paths.settings == expected / "settings.yaml"


def test_package_paths_supports_only_flat_package_names(tmp_path):
    repo = path.Path(tmp_path / "repo")
    package = repo / "corio"
    package.mkdir(parents=True)
    (repo / "pyproject.toml").write_text("[project]\nname = 'corio'\n")
    (package / "pyproject.package.toml").write_text("[project]\n")

    paths = path.PackagePaths(repo)

    assert paths.path == package
    assert paths.name == "corio"
    assert not hasattr(paths, "name_ns")


def test_path_submodule_app(monkeypatch):
    from corio.path.app import AppPaths
    import appdirs

    monkeypatch.setattr(appdirs, "user_data_dir", lambda **kwargs: "/tmp/corio-user-data")

    app_paths = AppPaths()
    value = app_paths.user_data_dir(appname="corio")
    assert isinstance(value, path.Path)
    assert str(value) == "/tmp/corio-user-data"


def test_path_submodule_type_guess(monkeypatch):
    from corio.path import type as path_type

    sentinel = object()
    monkeypatch.setattr(path_type, "guess", lambda _value: sentinel)

    assert path_type.guess("anything") is sentinel


def test_search_contents_groups_structured_matches_by_path(tmp_path):
    source = path.Path(tmp_path / "source.txt")
    source.write_text("hello\nworld hello\n")

    results = source.search.contents(["hello"])

    assert len(results) == 1
    result = results[0]
    assert result.path == source
    assert [match.line_number for match in result.matches] == [1, 2]
    assert isinstance(result.path, path.Path)


def test_search_files_returns_corio_paths(tmp_path):
    source = path.Path(tmp_path / "source.txt")
    source.write_text("hello\n")
    other = path.Path(tmp_path / "other.py")
    other.write_text("world\n")

    results = source.parent.search.files(globs=["*.txt"])

    assert results == [source]
    assert all(isinstance(result, path.Path) for result in results)


def make_dev_paths(tmp_path, name='sample'):
    repo = path.Path(tmp_path / 'repo')
    package = repo / name
    package.mkdir(parents=True)
    (repo / 'pyproject.toml').write_text(f"[project]\nname = '{name}'\n", encoding='utf-8')
    (package / 'pyproject.package.toml').symlink_to(repo / 'pyproject.toml')
    return path.PackagePaths(package)


def make_installed_paths(tmp_path, name='sampleapp'):
    package = path.Path(tmp_path / 'site-packages' / name)
    package.mkdir(parents=True)
    (package / 'pyproject.package.toml').write_text('[project]\n', encoding='utf-8')
    return path.PackagePaths(package)


def test_temp_uses_the_system_temp_directory():
    from tempfile import gettempdir

    assert path.Path.temp() == path.Path(gettempdir())


def test_get_serializers_selects_env_pair_for_dotenv_name(tmp_path):
    dotenv = path.Path(tmp_path / '.env')
    read_data, write_data = dotenv.get_serializers()

    assert read_data == dotenv.read_env
    assert write_data == dotenv.write_env

    unknown = path.Path(tmp_path / 'notes.unknown')
    assert unknown.get_serializers() == (unknown.read_text, unknown.write_text)


def test_app_returns_app_paths():
    from corio.path.app import AppPaths

    assert isinstance(path.Path.app(), AppPaths)


def test_type_property_infers_file_type(tmp_path):
    missing = path.Path(tmp_path / 'missing.dat')
    assert missing.type is None

    image = path.Path(tmp_path / 'image.dat')
    image.write_bytes(b'\x89PNG\r\n\x1a\n' + b'\x00' * 16)
    kind = image.type

    assert kind is not None
    assert kind.extension == 'png'
    assert kind.mime == 'image/png'


def test_created_uses_birthtime_when_the_platform_provides_it(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    path_file = path.Path(tmp_path / 'file.txt')
    path_file.write_text('x')

    class StatResult:
        st_birthtime = 1_700_000_000.0

    monkeypatch.setattr(path_file, 'stat', lambda: StatResult())

    assert path_file.created == datetime.fromtimestamp(1_700_000_000.0, tz=timezone.utc)


def test_pydantic_helpers_round_trip_paths():
    original = path.Path('/opt/data')

    assert path.Path.__serialize_pydantic__(original) == '/opt/data'
    assert path.Path.__deserialize_pydantic__('/opt/data') == original
    assert path.Path.__deserialize_pydantic__(original) is original


def test_metadata_read_requires_metadata_table(tmp_path):
    package = path.Path(tmp_path / 'corio')
    package.mkdir()
    (package / 'pyproject.package.toml').write_text('[project]\nname = "corio"\n', encoding='utf-8')

    with pytest.raises(KeyError):
        path.PackagePaths(package).metadata


def test_version_dev_is_declared_version_when_installed(tmp_path):
    paths = make_installed_paths(tmp_path)
    (paths.pyproject).write_text(
        '[tool.corio.metadata]\nversion = "1.2.3"\n', encoding='utf-8'
    )

    assert paths.is_dev is False
    assert paths.metadata.version_dev == '1.2.3'


def test_dev_data_paths_are_under_the_repository_checkout(tmp_path, monkeypatch):
    paths = make_dev_paths(tmp_path)
    monkeypatch.setattr(path.PackagePaths, 'dev_repo', path.Path(tmp_path / 'fmtr-home' / 'repo'))

    data = paths.data

    assert paths.is_dev is True
    assert data == tmp_path / 'fmtr-home' / 'repo' / 'sample' / 'data'
    assert paths.cache == data / 'cache'
    assert paths.artifact == data / 'artifact'
    assert paths.source == data / 'source'
    assert paths.hf == data / 'artifact' / 'hf'


def test_repo_scoped_paths(tmp_path):
    paths = make_dev_paths(tmp_path)

    assert paths.pyproject_repo == paths.repo / 'pyproject.toml'
    assert paths.docs == paths.repo / 'docs'
    assert paths.docs_config == paths.repo / 'mkdocs.yml'
    assert paths.ha_config == paths.repo / 'ha' / 'config.yaml'
    assert paths.ha_addon == paths.repo / 'ha' / 'addon'
    assert paths.ha_addon_changelog == paths.repo / 'ha' / 'addon' / 'CHANGELOG.md'
    assert paths.ha_addon_config == paths.repo / 'ha' / 'addon' / 'config.yaml'
    assert paths.changelog == paths.repo / 'CHANGELOG.md'
    assert paths.docs_changelog == paths.repo / 'docs' / 'changelog' / 'changelog.md'
    assert paths.readme == paths.repo / 'README.md'
    assert paths.license == paths.repo / 'LICENSE'
    assert paths.scripts == paths.repo / 'scripts'


def test_package_scoped_paths(tmp_path):
    paths = make_dev_paths(tmp_path)

    assert paths.entrypoint == paths.path / 'entrypoint.py'
    assert paths.entrypoints == paths.path / 'entrypoints'
    assert paths.assets == paths.path / 'assets'
    assert paths.tests == paths.path / 'tests'


def test_env_path_uses_repo_when_dev_and_cwd_otherwise(tmp_path, monkeypatch):
    dev = make_dev_paths(tmp_path)
    assert dev.env == dev.repo / '.env'

    installed = make_installed_paths(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert installed.env == path.Path(tmp_path) / '.env'


def test_repr_shows_the_package_path(tmp_path):
    paths = make_dev_paths(tmp_path)

    assert repr(paths) == f'PackagePaths("{paths.path}")'


@pytest.mark.parametrize(
    'method',
    [
        'user_config_dir',
        'site_config_dir',
        'site_data_dir',
        'user_cache_dir',
        'user_state_dir',
        'user_log_dir',
    ],
)
def test_app_paths_wraps_every_appdirs_directory(monkeypatch, method):
    import appdirs
    from corio.path.app import AppPaths

    expected = f'/tmp/corio-{method}'
    monkeypatch.setattr(appdirs, method, lambda **_kwargs: expected)

    value = getattr(AppPaths(), method)(appname='corio')

    assert isinstance(value, path.Path)
    assert str(value) == expected
