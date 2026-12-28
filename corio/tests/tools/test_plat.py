import platform
from types import SimpleNamespace

import pytest

from corio import plat


@pytest.fixture
def clear_cache():
    plat.is_wsl.cache_clear()
    yield
    plat.is_wsl.cache_clear()


def patch_uname(monkeypatch, system: str, release: str):
    monkeypatch.setattr(platform, 'uname', lambda: SimpleNamespace(system=system, release=release))


def test_is_wsl_is_true_for_a_microsoft_linux_release(clear_cache, monkeypatch):
    patch_uname(monkeypatch, 'Linux', '5.15.0-microsoft-standard-WSL2')

    assert plat.is_wsl() is True


def test_is_wsl_is_false_for_a_plain_linux_release(clear_cache, monkeypatch):
    patch_uname(monkeypatch, 'Linux', '6.6.0-generic')

    assert plat.is_wsl() is False


def test_is_wsl_is_false_on_windows(clear_cache, monkeypatch):
    patch_uname(monkeypatch, 'Windows', '11')

    assert plat.is_wsl() is False


def test_is_wsl_result_is_cached(clear_cache, monkeypatch):
    patch_uname(monkeypatch, 'Linux', '5.15.0-microsoft-standard-WSL2')
    assert plat.is_wsl() is True

    patch_uname(monkeypatch, 'Linux', '6.6.0-generic')
    assert plat.is_wsl() is True
    assert plat.is_wsl.cache_info().hits == 1
