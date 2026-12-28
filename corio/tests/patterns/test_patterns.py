import re
from contextlib import nullcontext
from dataclasses import dataclass

import pytest

patterns = pytest.importorskip("corio.patterns", exc_type=ImportError)


class DummyLogger:
    @staticmethod
    def span(_):
        return nullcontext()

    @staticmethod
    def debug(_):
        return None


@dataclass
class HostKey(patterns.Key):
    FILLS = {"name": r"[a-z]+"}
    host: str


@dataclass
class AmbiguousKey(patterns.Key):
    FILLS = {"name": r"(?P<__9>[a-z]+)"}
    host: str


@pytest.mark.parametrize('text, expected', [('carton!', 'carton'), ('cargo!', 'car'), ('cab!', 'cab')])
def test_alt_matches_longest_available_prefix(text, expected):
    pattern = patterns.alt('car', 'cab', 'carton')
    assert re.match(pattern, text).group() == expected


def test_transformer_single_pass(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())

    transformer = patterns.Transformer(
        items=[
            patterns.Item(
                source=HostKey(host=r"api\.{name}\.local"),
                target=HostKey(host="edge.{name}.local"),
            )
        ],
        default=None,
    )

    actual = transformer.get(HostKey(host="api.demo.local"))

    assert isinstance(actual, HostKey)
    assert actual.host == "edge.demo.local"


def test_transformer_default_when_no_match(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(items=[], default="missing")
    actual = transformer.get(HostKey(host="no-match.local"))
    assert actual == "missing"


def test_key_exposes_string_pattern_and_compiled_expression():
    key = HostKey(host=r"api\.{name}\.local")

    assert key.string == r"api\.{name}\.local"
    assert key.rx.pattern == key.pattern
    assert set(key.rx.groupindex) == {"host", "name"}


def test_transformer_recompile_only_takes_effect_when_caching_is_cleared(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(
        items=[patterns.Item(source=HostKey(host=r"a\.{name}"), target=HostKey(host="b.{name}"))],
    )

    assert transformer.get(HostKey(host="a.demo")).host == "b.demo"

    transformer.items.append(patterns.Item(source=HostKey(host=r"b\.{name}"), target=HostKey(host="c.{name}")))
    assert transformer.get(HostKey(host="b.demo")) is None

    transformer.compile(clear=False)
    assert transformer.get(HostKey(host="b.demo")) is None

    transformer.compile(clear=True)
    assert transformer.get(HostKey(host="b.demo")).host == "c.demo"


def test_transformer_maps_to_a_plain_target(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(
        items=[patterns.Item(source=HostKey(host=r"api\.{name}\.local"), target="edge")],
    )

    assert transformer.get(HostKey(host="api.demo.local")) == "edge"


def test_transformer_rejects_rules_with_ambiguous_groups(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(
        items=[patterns.Item(source=AmbiguousKey(host=r"{name}"), target=AmbiguousKey(host="other"))],
    )

    with pytest.raises(ValueError):
        transformer.get(AmbiguousKey(host="demo"))


def test_transformer_recursive_rewrites_until_a_fixed_point(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(
        is_recursive=True,
        items=[
            patterns.Item(source=HostKey(host=r"a\.{name}"), target=HostKey(host="b.{name}")),
            patterns.Item(source=HostKey(host=r"b\.{name}"), target=HostKey(host="c.{name}")),
        ],
    )

    actual = transformer.get(HostKey(host="a.demo"))

    assert isinstance(actual, HostKey)
    assert actual.host == "c.demo"


def test_transformer_recursive_stops_when_a_rule_returns_a_value(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(
        is_recursive=True,
        items=[patterns.Item(source=HostKey(host=r"a\.{name}"), target="done")],
    )

    assert transformer.get(HostKey(host="a.demo")) == "done"


def test_transformer_recursive_returns_the_key_when_nothing_matches(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(
        is_recursive=True,
        items=[patterns.Item(source=HostKey(host=r"a\.{name}"), target=HostKey(host="b.{name}"))],
    )

    key = HostKey(host="demo")
    assert transformer.get(key) is key


def test_transformer_recursive_detects_circular_rewrites(monkeypatch):
    monkeypatch.setattr(patterns, "logger", DummyLogger())
    transformer = patterns.Transformer(
        is_recursive=True,
        items=[
            patterns.Item(source=HostKey(host=r"a\.{name}"), target=HostKey(host="b.{name}")),
            patterns.Item(source=HostKey(host=r"b\.{name}"), target=HostKey(host="a.{name}")),
        ],
    )

    with pytest.raises(patterns.RewriteCircularLoopError):
        transformer.get(HostKey(host="a.demo"))
