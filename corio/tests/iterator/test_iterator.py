import random
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import timedelta

import pytest

from corio import dt, iterator


class _NoopLogger:
    @staticmethod
    def span(_message, **fields):
        return nullcontext()

    @staticmethod
    def info(_message, **fields):
        return None


def test_enlist_and_dedupe():
    assert iterator.enlist("x") == ["x"]
    assert iterator.enlist(["x"]) == ["x"]
    assert iterator.dedupe(["a", "b", "a", "c"]) == ["a", "b", "c"]


def test_dict_records_to_lists_and_chunking():
    data = [{"a": 1}, {"b": 2}]
    as_lists = iterator.dict_records_to_lists(data, missing=None)
    assert as_lists == {"a": [1, None], "b": [None, 2]}

    assert iterator.chunk_data([1, 2, 3, 4, 5], size=2) == [[1, 2], [3, 4], [5]]
    assert iterator.get_batch_sizes(total=10, num_batches=3) == [4, 3, 3]
    assert list(iterator.rebatch([[1, 2], [3], [4, 5]], size=2)) == [(1, 2), (3, 4), (5,)]


def test_strip_none_flatten_tree_and_iterdiffer():
    assert iterator.strip_none(1, None, 2) == [1, 2]

    tree = {"a": {"b": 1}, "list": [2, 3]}
    flat = iterator.flatten_tree(tree, sep=".")
    assert flat["a.b"] == 1
    assert flat["list.[0]"] == 2
    assert flat["list.[1]"] == 3

    diff = iterator.IterDiffer(before=[1, 2], after=[2, 3])
    assert diff.added == {3}
    assert diff.removed == {1}
    assert diff.same == {2}
    assert diff.is_changed is True


@dataclass
class _Obj:
    key: str
    value: int


@dataclass
class _OtherObj:
    key: str
    value: int


@dataclass
class _Tool:
    category: str
    name: str


def test_ilist_lookup_by_attr_and_key():
    objects = iterator.ilist([_Obj(key="a", value=1), _OtherObj(key="b", value=2)])
    assert objects.key["a"].value == 1
    assert objects.cls[_OtherObj].value == 2

    dicts = iterator.ilist([{"id": "x", "value": 1}, {"id": "y", "value": 2}])
    assert dicts.id["y"]["value"] == 2


def test_ilist_chains_and_fdict_groups_values():
    tools = iterator.ilist([
        _Tool(category="tools", name="builder"),
        _Tool(category="tools", name="runner"),
        _Tool(category="utils", name="formatter"),
    ])

    assert [tool.name for tool in tools.category["tools", ...]] == ["builder", "runner"]
    assert tools.category["utils", ...].name["formatter"].name == "formatter"
    assert tools.category["utils", ...][0].name == "formatter"


def test_ilist_cls_requires_a_singleton():
    tools = iterator.ilist([_Tool("tools", "builder"), _Tool("tools", "runner")])

    with pytest.raises(KeyError):
        tools.cls[_Tool]


def test_fdict_groups_items_and_is_immutable():
    values = iterator.fdict((("key", 1), ("key", 2), ("other", 3)))
    missing = object()

    assert values["key", ...] == [1, 2]
    assert values["other"] == 3
    assert values.get("other") == 3
    assert values.get("missing") is None
    assert values.get("missing", missing) is missing

    with pytest.raises(KeyError):
        values.get("key")

    with pytest.raises(TypeError):
        values["key"] = 4
    with pytest.raises(TypeError):
        values.update({"key": 4})


def test_iterator_yields_datum_with_stats(monkeypatch):
    monkeypatch.setattr(iterator, "logger", _NoopLogger())
    wrapped = iterator.Iterator([10, 20])
    values = list(wrapped)

    assert values == [10, 20]
    assert wrapped.count == 2
    assert wrapped.total == 2
    assert wrapped.percentage == 100.0


def test_iterator_logs_spans_and_completion():
    events = []

    class DummyLogger:
        @staticmethod
        def span(message, **fields):
            events.append(("span", message.format(**fields)))
            return nullcontext()

        @staticmethod
        def info(message, **fields):
            events.append(("info", message.format(**fields)))

    class Doc:
        pass

    docs = [Doc(), Doc()]
    original_logger = iterator.logger
    iterator.logger = DummyLogger()
    try:
        wrapped = iterator.Iterator(docs)
        list(wrapped)
    finally:
        iterator.logger = original_logger

    span_events = [message for kind, message in events if kind == "span"]
    info_events = [message for kind, message in events if kind == "info"]

    assert span_events[0].startswith("Iterating")
    assert span_events[1].startswith("Processing Doc 1/2: 50.0%")
    assert "elapsed=" in span_events[1]
    assert span_events[2].startswith("Processing Doc 2/2: 100.0%")
    assert "elapsed=" in span_events[2]
    assert any(message.startswith("Completed 2 Docs") for message in info_events)


def test_iterator_warns_when_count_exceeds_total():
    events = []

    class DummyLogger:
        @staticmethod
        def span(message, **fields):
            events.append(("span", message.format(**fields)))
            return nullcontext()

        @staticmethod
        def info(message, **fields):
            events.append(("info", message.format(**fields)))

        @staticmethod
        def warning(message, **fields):
            events.append(("warning", message.format(**fields)))

    original_logger = iterator.logger
    iterator.logger = DummyLogger()
    try:
        wrapped = iterator.Iterator([1, 2, 3], total=2)
        values = list(wrapped)
    finally:
        iterator.logger = original_logger

    warning_events = [message for kind, message in events if kind == "warning"]

    assert values == [1, 2, 3]
    assert wrapped.count == 3
    assert warning_events == ["Count exceeded total: 3/2"]


def test_iterator_calls_close_on_underlying_iterator_on_completion(monkeypatch):
    monkeypatch.setattr(iterator, "logger", _NoopLogger())

    class ClosableIterator:
        def __init__(self):
            self.closed = False
            self.values = iter([1, 2, 3])

        def __iter__(self):
            return self

        def __next__(self):
            return next(self.values)

        def close(self):
            self.closed = True

    closable = ClosableIterator()
    wrapped = iterator.Iterator(closable)

    assert list(wrapped) == [1, 2, 3]
    assert closable.closed is True


def test_iterator_calls_close_on_underlying_iterator_on_early_stop(monkeypatch):
    monkeypatch.setattr(iterator, "logger", _NoopLogger())

    class ClosableIterator:
        def __init__(self):
            self.closed = False
            self.values = iter([1, 2, 3])

        def __iter__(self):
            return self

        def __next__(self):
            return next(self.values)

        def close(self):
            self.closed = True

    closable = ClosableIterator()
    wrapped = iterator.Iterator(closable)

    for value in wrapped:
        assert value == 1
        break

    assert wrapped.count == 1
    assert closable.closed is True


def test_iterator_uses_custom_total_when_len_unavailable(monkeypatch):
    monkeypatch.setattr(iterator, "logger", _NoopLogger())

    def gen():
        yield "a"
        yield "b"

    wrapped = iterator.Iterator(gen(), total=5)
    values = list(wrapped)

    assert values == ["a", "b"]
    assert wrapped.total == 5
    assert wrapped.count == 2


def test_iterator_unknown_total_when_len_unavailable_and_no_total(monkeypatch):
    monkeypatch.setattr(iterator, "logger", _NoopLogger())

    def gen():
        yield "a"
        yield "b"

    wrapped = iterator.Iterator(gen())
    values = list(wrapped)

    assert values == ["a", "b"]
    assert wrapped.total is None
    assert wrapped.count == 2
    assert wrapped.percentage is None
    assert wrapped.eta is None


def test_iterator_supports_context_manager():
    events = []

    class DummyLogger:
        @staticmethod
        def span(message, **fields):
            events.append(("span", message.format(**fields)))
            return nullcontext()

        @staticmethod
        def info(message, **fields):
            events.append(("info", message.format(**fields)))

    original_logger = iterator.logger
    iterator.logger = DummyLogger()
    try:
        with iterator.Iterator([1, 2, 3]):
            pass
    finally:
        iterator.logger = original_logger

    span_events = [message for kind, message in events if kind == "span"]
    info_events = [message for kind, message in events if kind == "info"]

    assert len(span_events) == 1
    assert span_events[0].startswith("Iterating")
    assert any(message.startswith("Completed 1 item") for message in info_events)


MUTATIONS = {
    "del": lambda values: values.__delitem__("key"),
    "setitem": lambda values: values.__setitem__("key", 4),
    "clear": lambda values: values.clear(),
    "pop": lambda values: values.pop("key"),
    "popitem": lambda values: values.popitem(),
    "setdefault": lambda values: values.setdefault("key"),
    "update": lambda values: values.update({"key": 4}),
    "ior": lambda values: values.__ior__({"key": 4}),
}


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_fdict_rejects_every_mutation(name):
    values = iterator.fdict((("key", 1), ("key", 2), ("other", 3)))
    before = dict(values)

    with pytest.raises(TypeError):
        MUTATIONS[name](values)

    assert dict(values) == before


def _timed(count: int, total: int, elapsed: timedelta) -> iterator.IteratorBase:
    wrapped = iterator.Iterator([], total=total)
    wrapped.count = count
    wrapped.item = 1
    wrapped.started_at = dt.now() - elapsed
    return wrapped


def test_iterator_rate_uses_full_elapsed_duration():
    wrapped = _timed(count=10, total=100, elapsed=timedelta(days=1, seconds=10))

    assert wrapped.rate == pytest.approx(10 / 86410, rel=1e-3)


def test_iterator_rate_and_eta_from_elapsed_window():
    wrapped = _timed(count=20, total=30, elapsed=timedelta(seconds=10))

    assert wrapped.rate == pytest.approx(2.0, rel=1e-3)
    assert wrapped.eta == timedelta(seconds=5)


def test_iterator_eta_clamps_to_zero_when_over_total():
    wrapped = _timed(count=20, total=10, elapsed=timedelta(seconds=10))

    assert wrapped.eta == timedelta(0)


def test_iterator_stat_texts_when_timed():
    wrapped = _timed(count=20, total=30, elapsed=timedelta(seconds=10))

    assert wrapped.count_text == "count=20"
    assert wrapped.percentage_text == "66.7%"
    assert wrapped.rate_text == "2.00 ints"
    assert wrapped.avg_rate_text == "avg=2.00 ints/s"
    assert wrapped.eta_text.startswith("eta=0:00:05 wall=")
    assert wrapped.elapsed_text.startswith("elapsed=0:00:10")


def test_iterator_stat_texts_absent_before_timing_starts(monkeypatch):
    monkeypatch.setattr(iterator, "logger", _NoopLogger())
    wrapped = iterator.Iterator([1, 2], total=2)

    assert wrapped.elapsed is None
    assert wrapped.elapsed_text is None
    assert wrapped.rate is None
    assert wrapped.eta is None
    assert wrapped.rate_text is None
    assert wrapped.avg_rate_text is None
    assert wrapped.eta_text is None


def test_get_class_lookup_names_and_custom_key():
    lookup = iterator.get_class_lookup(_Obj, _Tool)

    assert lookup == {"_Obj": _Obj, "_Tool": _Tool}
    assert iterator.get_class_lookup() == {}
    custom = iterator.get_class_lookup(_Obj, name_function=lambda cls: cls.__name__.lower())
    assert custom == {"_obj": _Obj}


@pytest.mark.asyncio
async def test_async_iterator_yields_stats_and_closes_source(monkeypatch):
    monkeypatch.setattr(iterator, "logger", _NoopLogger())
    closed = False

    async def source():
        nonlocal closed
        try:
            yield "delete:1"
            yield "upsert:2"
        finally:
            closed = True

    wrapped = iterator.AsyncIterator(source(), total=2)
    values = [value async for value in wrapped]

    assert values == ["delete:1", "upsert:2"]
    assert wrapped.count == 2
    assert wrapped.total == 2
    assert wrapped.percentage == 100.0
    assert closed is True


def test_iterator_span_context_manager():
    events = []

    class DummyLogger:
        @staticmethod
        def span(message, **fields):
            events.append(("span", message.format(**fields)))
            return nullcontext()

        @staticmethod
        def info(message, **fields):
            events.append(("info", message.format(**fields)))

    original_logger = iterator.logger
    iterator.logger = DummyLogger()
    try:
        with iterator.Iterator.span():
            pass
    finally:
        iterator.logger = original_logger

    span_events = [message for kind, message in events if kind == "span"]
    info_events = [message for kind, message in events if kind == "info"]

    assert len(span_events) == 1
    assert span_events[0].startswith("Iterating")
    assert any(message.startswith("Completed 1 item") for message in info_events)


@pytest.mark.asyncio
async def test_async_iterator_warns_when_count_exceeds_total(monkeypatch):
    warnings = []

    class DummyLogger:
        @staticmethod
        def span(_message, **fields):
            return nullcontext()

        @staticmethod
        def info(_message, **fields):
            return None

        @staticmethod
        def warning(message, **fields):
            warnings.append(message.format(**fields))

    monkeypatch.setattr(iterator, "logger", DummyLogger())

    async def source():
        for value in (1, 2, 3):
            yield value

    wrapped = iterator.AsyncIterator(source(), total=2)
    values = [value async for value in wrapped]

    assert values == [1, 2, 3]
    assert wrapped.count == 3
    assert any("3/2" in message for message in warnings)


@pytest.mark.parametrize("seed", range(12))
def test_chunking_invariants(seed):
    rng = random.Random(seed)
    data = [rng.randint(-9, 9) for _ in range(rng.randint(0, 40))]
    size = rng.randint(1, 7)

    chunks = iterator.chunk_data(data, size)
    assert [item for chunk in chunks for item in chunk] == data
    assert all(len(chunk) <= size for chunk in chunks)
    assert all(len(chunk) == size for chunk in chunks[:-1])
    assert len(chunks) == -(-len(data) // size)

    rebatched = list(iterator.rebatch([list(chunk) for chunk in chunks], size))
    assert [item for chunk in rebatched for item in chunk] == data
    assert all(len(chunk) == size for chunk in rebatched[:-1])

    num_batches = rng.randint(1, 6)
    sizes = iterator.get_batch_sizes(len(data), num_batches)
    assert sum(sizes) == len(data)
    assert len(sizes) == num_batches
    assert max(sizes) - min(sizes) <= 1


@pytest.mark.parametrize("seed", range(12))
def test_dedupe_and_enlist_invariants(seed):
    rng = random.Random(seed)
    items = [rng.choice("abcd") for _ in range(rng.randint(0, 20))]

    deduped = iterator.dedupe(items)
    assert set(deduped) == set(items)
    assert len(set(deduped)) == len(deduped)
    assert deduped == [key for index, key in enumerate(items) if items.index(key) == index]
    assert iterator.dedupe(deduped) == deduped

    for value in (None, 0, "", "x", (1,), {"a": 1}):
        assert iterator.enlist(value) == [value]

    listed = [1, 2]
    assert iterator.enlist(listed) is listed


@pytest.mark.parametrize("seed", range(12))
def test_iterdiffer_partition_invariants(seed):
    rng = random.Random(seed)
    universe = list(range(8))
    before = rng.sample(universe, rng.randint(0, 8))
    after = rng.sample(universe, rng.randint(0, 8))

    diff = iterator.IterDiffer(before, after)
    assert diff.added == set(after) - set(before)
    assert diff.removed == set(before) - set(after)
    assert diff.same == set(before) & set(after)
    assert not diff.added & diff.removed
    assert diff.added | diff.removed | diff.same == set(before) | set(after)
    assert diff.is_changed is bool(diff.added or diff.removed)


def _count_leaves(node) -> int:
    if isinstance(node, dict):
        return sum(_count_leaves(value) for value in node.values())
    if isinstance(node, list):
        return sum(_count_leaves(value) for value in node)
    return 1


@pytest.mark.parametrize("seed", range(12))
def test_flatten_tree_invariants(seed):
    rng = random.Random(seed)

    def make(depth: int):
        if depth >= 2 or rng.random() < 0.4:
            return rng.randint(0, 9)
        if rng.random() < 0.5:
            return {f"k{i}": make(depth + 1) for i in range(rng.randint(0, 3))}
        return [make(depth + 1) for _ in range(rng.randint(0, 3))]

    data = make(0)
    flat = iterator.flatten_tree(data)
    sep_flat = iterator.flatten_tree(data, sep=".")

    assert len(flat) == _count_leaves(data)
    assert len(sep_flat) == len(flat)
    assert sorted(flat.values()) == sorted(sep_flat.values())


@pytest.mark.parametrize("seed", range(12))
def test_ilist_lookup_ambiguity_invariants(seed):
    rng = random.Random(seed)
    keys = [f"k{rng.randint(0, 3)}" for _ in range(rng.randint(1, 8))]
    objects = iterator.ilist([_Obj(key=key, value=index) for index, key in enumerate(keys)])

    for key in set(keys):
        expected = [index for index, item in enumerate(keys) if item == key]
        matches = objects.key[key, ...]
        assert [match.value for match in matches] == expected

        if len(expected) == 1:
            assert objects.key[key].value == expected[0]
        else:
            with pytest.raises(KeyError):
                objects.key[key]

    assert objects.current is objects[0]
