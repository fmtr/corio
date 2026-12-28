import importlib.util
import random
from typing import Annotated, Optional, Union

import pytest

from corio import datatype
from corio.tests import helpers
from corio.tools import Raise

HAS_PANDAS = importlib.util.find_spec('pandas') is not None


class Exploding:
    """

    Value whose stringification fails, to exercise the conversion-failure path.

    """

    def __str__(self) -> str:
        raise ValueError('cannot stringify')


@helpers.parametrize(
    'raw, expected',
    [
        ('true', True),
        ('1', True),
        ('y', True),
        ('yes', True),
        ('on', True),
        ('false', False),
        (0, False),
        ('f', False),
        ('n', False),
        ('no', False),
        ('nooo', False),
        ('zzz', False),
    ]
)
def test_to_bool(raw, expected):
    actual = datatype.to_bool(raw)
    assert actual == expected


@helpers.parametrize(
    'raw, expected',
    [(True, True), (False, False), ('True', True), ('YES', True), ('  yes', False), ('', False), (None, False)]
)
def test_to_bool_is_idempotent_and_case_sensitive(raw, expected):
    actual = datatype.to_bool(raw)
    assert actual is expected
    assert datatype.to_bool(actual) is expected


def test_to_bool_raises_when_conversion_fails_and_default_is_raise():
    raw = Exploding()

    with pytest.raises(datatype.TypeConversionFailed) as caught:
        datatype.to_bool(raw, Raise)

    assert str(caught.value) == datatype.get_failure_message(raw, bool)


def test_to_bool_returns_the_default_when_conversion_fails():
    assert datatype.to_bool(Exploding(), 'fallback') == 'fallback'
    assert datatype.to_bool(Exploding()) is None


@helpers.parametrize(
    'value, expected',
    [
        (0, True), (-1, True), (3.5, True), (True, True), (complex(1, 2), True),
        ('1', False), ('', False), (None, False), ([1], False), ({1: 2}, False), (b'1', False),
    ]
)
def test_is_numeric(value, expected):
    assert datatype.is_numeric(value) is expected


def test_is_numeric_accepts_other_number_types():
    from decimal import Decimal
    from fractions import Fraction

    assert datatype.is_numeric(Decimal('1.5')) is True
    assert datatype.is_numeric(Fraction(1, 3)) is True


def test_is_nan_is_import_tolerant():
    assert datatype.is_nan(float('nan')) == HAS_PANDAS

    for value in (0, 1, -1, 3.5, '', 'nan', 'None', float('inf'), True):
        assert datatype.is_nan(value) == False


def test_is_none_covers_none_and_nan():
    assert datatype.is_none(None) is True
    assert datatype.is_none(float('nan')) is HAS_PANDAS

    for value in (0, '', [], {}, False, 'None'):
        assert datatype.is_none(value) is False


def test_none_else_returns_the_default_only_for_missing_values():
    assert datatype.none_else(None, 'd') == 'd'
    assert datatype.none_else('v', 'd') == 'v'
    assert datatype.none_else(0, 'd') == 0

    result = datatype.none_else(float('nan'), 'd')
    assert (result == 'd') is HAS_PANDAS


@helpers.parametrize(
    'annotation, expected',
    [
        (None, True),
        (int | None, True),
        (Optional[int], True),
        (Union[int, None], True),
        (Optional[Annotated[int, 'meta']], True),
        (Annotated[int | None, 'meta'], True),
        (Annotated[int, 'meta'], False),
        (int, False),
        (int | str, False),
        (list[int], False),
        (dict[str, int], False),
    ]
)
def test_is_optional(annotation, expected):
    assert datatype.is_optional(annotation) is expected


def make_value(rng: random.Random) -> tuple[object, bool]:
    """

    Build a synthetic value plus whether it should count as numeric.

    """
    kind = rng.choice(['int', 'float', 'str', 'bool', 'none', 'seq'])

    if kind == 'int':
        return rng.randint(-1000, 1000), True
    if kind == 'float':
        return rng.uniform(-100, 100), True
    if kind == 'bool':
        return rng.choice([True, False]), True
    if kind == 'none':
        return None, False
    if kind == 'seq':
        return [rng.randint(0, 9) for _ in range(rng.randint(0, 3))], False

    return ''.join(rng.choice('abcXY0123 ') for _ in range(rng.randint(0, 6))), False


def test_type_helpers_hold_invariants_for_generated_values():
    rng = random.Random(20261228)

    for _ in range(200):
        value, is_number = make_value(rng)

        assert datatype.is_numeric(value) is is_number
        assert isinstance(datatype.to_bool(value), bool)
        assert datatype.to_bool(datatype.to_bool(value)) is datatype.to_bool(value)

        if datatype.is_none(value):
            assert datatype.none_else(value, 'sentinel') == 'sentinel'
        else:
            assert datatype.none_else(value, 'sentinel') is value


def test_is_optional_wraps_and_unwraps_generated_types():
    for type_type in (int, str, float, bool, list, dict):
        assert datatype.is_optional(type_type | None) is True
        assert datatype.is_optional(type_type) is False
        assert datatype.is_optional(Annotated[type_type | None, 'meta']) is True
