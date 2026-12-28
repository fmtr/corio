import random
from contextlib import nullcontext
from datetime import datetime, timedelta

import pytest

import corio.caching as caching_module
from corio.caching import Disk, Dump, TLRU


class NoopLogger:
    """Stand-in logger that swallows cache logging output."""

    def span(self, _message):
        return nullcontext()

    def debug(self, _message):
        return None

    def info(self, _message):
        return None

    def warning(self, _message):
        return None



def test_disk_nested_dump(tmp_path):
    cache = Disk(tmp_path / "cache")

    cache.setdefault("svc", Disk)["enabled"] = True
    cache["count"] = 2

    dumped = cache.dump()
    assert dumped["count"] == 2
    assert dumped["svc"]["enabled"] is True


def test_tlru_expire_with_custom_timer(monkeypatch):
    class DummyLogger:
        @staticmethod
        def span(_):
            return nullcontext()

        @staticmethod
        def debug(_):
            return None

    monkeypatch.setattr(caching_module, "logger", DummyLogger())

    now = [0]
    cache = TLRU(maxsize=4, timer=lambda: now[0], ttu_static=5, desc="test")
    cache["k1"] = "v1"

    assert "k1" in cache
    now[0] = 6
    expired = cache.expire()

    assert expired == [("k1", "v1")]
    assert "k1" not in cache


def test_tlru_evicts_when_maxsize_exceeded(monkeypatch):
    class DummyLogger:
        @staticmethod
        def span(_):
            return nullcontext()

        @staticmethod
        def debug(_):
            return None

    monkeypatch.setattr(caching_module, "logger", DummyLogger())

    now = [0]
    cache = TLRU(maxsize=2, timer=lambda: now[0], ttu_static=100, desc="test")
    cache["k1"] = "v1"
    cache["k2"] = "v2"
    cache["k3"] = "v3"

    assert len(cache) == 2
    assert "k3" in cache


def test_disk_deep_setdefault_and_data_property(tmp_path):
    cache = Disk(tmp_path / "cache")
    cache.setdefault("c", Disk).setdefault("c1", Disk)["subkey"] = 0.1
    cache["c"]["test"] = False
    cache["val"] = 123
    cache.setdefault("b", Disk)["value3"] = [789, True]

    dumped = cache.data
    assert dumped["c"]["c1"]["subkey"] == 0.1
    assert dumped["c"]["test"] is False
    assert dumped["b"]["value3"] == [789, True]
    assert dumped["val"] == 123


def test_disk_requires_existing_parent(tmp_path):
    with pytest.raises(FileNotFoundError):
        Disk(tmp_path / "absent" / "cache")


def test_disk_reopen_discovers_children(tmp_path):
    path = tmp_path / "cache"
    cache = Disk(path)
    cache.setdefault("sub", Disk).setdefault("deep", Disk)["leaf"] = "kept"
    cache["plain"] = 1

    reopened = Disk(path)
    assert set(reopened.children) == {"sub"}
    assert set(reopened["sub"].children) == {"deep"}
    assert reopened["sub"]["deep"]["leaf"] == "kept"
    assert reopened["plain"] == 1
    assert reopened.dump() == cache.dump()


def test_disk_create_rejects_existing_child(tmp_path):
    cache = Disk(tmp_path / "cache")
    cache.create("dup")

    with pytest.raises(KeyError):
        cache.create("dup")


def test_disk_create_rejects_existing_value(tmp_path):
    cache = Disk(tmp_path / "cache")
    cache["dup"] = 1

    with pytest.raises(KeyError):
        cache.create("dup")

    assert cache["dup"] == 1


def test_disk_setitem_class_creates_child(tmp_path):
    cache = Disk(tmp_path / "cache")
    cache["made"] = Disk

    assert isinstance(cache["made"], Disk)
    assert cache["made"].path == cache.path / "made"


def test_disk_repr_shows_path(tmp_path):
    cache = Disk(tmp_path / "cache")
    text = repr(cache)

    assert cache.__class__.__name__ in text
    assert str(cache.path) in text


def test_disk_iterkeys_includes_children(tmp_path):
    cache = Disk(tmp_path / "cache")
    cache.create("child")
    cache["value"] = 1

    assert sorted(cache.iterkeys()) == ["child", "value"]
    assert sorted(key for key, _ in cache.items()) == ["child", "value"]


def test_disk_setdefault_keeps_existing_child(tmp_path):
    cache = Disk(tmp_path / "cache")
    child = cache.setdefault("kept", Disk)
    child["x"] = 1

    assert cache.setdefault("kept", Disk) is child
    assert cache["kept"]["x"] == 1


def test_disk_dump_is_dump_subclass(tmp_path):
    cache = Disk(tmp_path / "cache")
    cache.create("child")

    dumped = cache.dump()
    assert isinstance(dumped, Dump)
    assert isinstance(dumped["child"], Dump)


SPEC_SEEDS = list(range(12))


@pytest.mark.parametrize("seed", SPEC_SEEDS)
def test_disk_nested_roundtrip_invariant(tmp_path, seed):
    rng = random.Random(seed)

    type Spec = dict[str, int | Spec]

    def make_spec(depth: int) -> Spec:
        spec = {}
        for index in range(rng.randint(0, 4)):
            if depth < 2 and rng.random() < 0.5:
                spec[f"n{index}"] = make_spec(depth + 1)
            else:
                spec[f"v{index}"] = rng.randint(-1000, 1000)
        return spec

    def apply(cache, spec):
        for key, value in spec.items():
            if isinstance(value, dict):
                cache.create(key)
                apply(cache[key], value)
            else:
                cache[key] = value

    spec = make_spec(0)
    path = tmp_path / "cache"
    cache = Disk(path)
    apply(cache, spec)

    assert cache.dump() == spec

    reopened = Disk(path)
    assert reopened.dump() == spec
    assert sorted(reopened.iterkeys()) == sorted(spec)


def test_tlru_cache_desc_defaults_to_class_name():
    assert TLRU(ttu_static=1).cache_desc == "TLRU"
    assert TLRU(ttu_static=1, desc="custom").cache_desc == "custom"


def test_tlru_get_ttu_adds_static_ttu():
    cache = TLRU(ttu_static=timedelta(seconds=30))
    now = datetime(2030, 1, 1, 12, 0, 0)

    assert cache.get_ttu("k", "v", now) == now + timedelta(seconds=30)


def test_tlru_dump_and_data(monkeypatch):
    monkeypatch.setattr(caching_module, "logger", NoopLogger())

    now = [0]
    cache = TLRU(maxsize=4, timer=lambda: now[0], ttu_static=100, desc="dump")
    cache["a"] = 1
    cache["b"] = 2

    dumped = cache.dump()
    assert isinstance(dumped, Dump)
    assert dumped == {"a": 1, "b": 2}
    assert cache.data == dumped


@pytest.mark.parametrize("seed", list(range(8)))
def test_tlru_seeded_operation_invariants(monkeypatch, seed):
    monkeypatch.setattr(caching_module, "logger", NoopLogger())

    rng = random.Random(seed)
    now = [0.0]
    cache = TLRU(
        maxsize=rng.randint(1, 5),
        timer=lambda: now[0],
        ttu_static=rng.choice([1, 2, 5]),
        desc="fuzz",
    )

    for _ in range(40):
        key = f"k{rng.randint(0, 9)}"
        roll = rng.random()

        if roll < 0.5:
            cache[key] = rng.randint(0, 100)
        elif roll < 0.65:
            cache.get(key)
        elif roll < 0.85:
            for expired_key, _ in cache.expire(now[0]):
                assert expired_key not in cache
        else:
            now[0] += rng.uniform(0, 6)

        assert len(cache) <= cache.maxsize
        assert set(cache.dump()) == set(cache.keys())
