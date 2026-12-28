import random
from dataclasses import dataclass, field, fields as get_fields_tuple

import pytest

from corio.dataclass import get_enabled_fields, get_fields, get_metadata


@dataclass
class Spec:
    plain: str
    optional: str | None = None
    hidden: int = field(default=0, init=False, metadata={'enabled': False, 'unit': 'ms'})
    shown: int = field(default=1, metadata={'enabled': True, 'unit': 'ms'})


def test_get_fields_returns_every_field_in_declaration_order():
    actual = list(get_fields(Spec))
    assert actual == [datum.name for datum in get_fields_tuple(Spec)]


def test_get_fields_filters_on_field_attributes():
    assert list(get_fields(Spec, init=False)) == ['hidden']
    assert list(get_fields(Spec, init=True)) == ['plain', 'optional', 'shown']
    assert list(get_fields(Spec, init=True, type=int)) == ['shown']


def test_get_fields_with_contradictory_filters_is_empty():
    assert get_fields(Spec, init=False, type=str) == {}


def test_get_metadata_covers_every_field():
    metadata = get_metadata(Spec)
    assert metadata['hidden'] == {'enabled': False, 'unit': 'ms'}
    assert metadata['shown'] == {'enabled': True, 'unit': 'ms'}
    assert metadata['plain'] == {}
    assert set(metadata) == {datum.name for datum in get_fields_tuple(Spec)}


def test_get_metadata_filters_before_reading_metadata():
    metadata = get_metadata(Spec, init=False)
    assert metadata == {'hidden': {'enabled': False, 'unit': 'ms'}}


def test_get_enabled_fields_selects_on_metadata_flag():
    assert get_enabled_fields(Spec, 'enabled', default=False) == ['shown']
    assert get_enabled_fields(Spec, 'enabled', enabled=False, default=True) == ['hidden']


def test_get_enabled_fields_accepts_a_dict_as_the_key():
    assert get_enabled_fields(Spec, {'enabled': None}, default=False) == ['shown']


def test_get_enabled_fields_requires_the_key_without_a_default():
    with pytest.raises(KeyError):
        get_enabled_fields(Spec, 'enabled')


def test_get_enabled_fields_honours_filters():
    assert get_enabled_fields(Spec, 'enabled', enabled=False, default=False, init=False) == ['hidden']


def make_class(seed: int) -> tuple[type, set[str]]:
    """

    Build a dataclass with seeded fields/metadata, returning it and the enabled field names.

    """
    rng = random.Random(seed)
    names = [f'field_{index}' for index in range(rng.randint(0, 6))]
    annotations = {}
    defaults = {}
    enabled = set()

    for index, name in enumerate(names):
        is_enabled = rng.random() < 0.5
        annotations[name] = int
        defaults[name] = field(default=index, metadata={'enabled': is_enabled})
        if is_enabled:
            enabled.add(name)

    obj = type(f'Generated{seed}', (), {'__annotations__': annotations, **defaults})
    return dataclass(obj), enabled


def test_field_helpers_agree_with_the_dataclass_for_generated_classes():
    for seed in range(24):
        cls, enabled = make_class(seed)
        expected = {datum.name for datum in get_fields_tuple(cls)}

        assert set(get_fields(cls)) == expected
        assert set(get_metadata(cls)) == expected
        assert set(get_enabled_fields(cls, 'enabled', default=False)) == enabled
        assert set(get_enabled_fields(cls, 'enabled', enabled=False, default=False)) == expected - enabled
