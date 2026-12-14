import sys

import pytest
from pydantic import ValidationError

from corio import sets


class Options(sets.BaseCLI, cli_parse_args=True):
    count: int
    limit: int


def test_settings_errors_use_cli_exit(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['sample', '--count', 'hidden-value', '--limit', 'other-value'])
    with pytest.raises(ValidationError):
        Options()
    with pytest.raises(SystemExit) as result:
        Options.launch_cli()
    assert result.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert 'sample' in captured.err
    assert 'hidden-value' not in captured.err
    assert 'other-value' not in captured.err
    for name in Options.model_fields:
        assert captured.err.count(name) >= 2


def test_command_validation_is_not_a_usage_error(monkeypatch):
    class Command(sets.BaseCLI, cli_parse_args=True):
        async def run(self):
            Options.model_validate({'count': 'invalid', 'limit': 2})

    monkeypatch.setattr(sys, 'argv', ['sample'])
    with pytest.raises(ValidationError):
        Command.launch_cli()
