import random

import pandas as pd

from corio import metric


def test_get_peloton_keeps_values_within_the_factor_of_the_top():
    data = pd.Series([100, 90, 50, 10])

    peloton = metric.get_peloton(data, factor=0.2)

    assert peloton.tolist() == [True, True, False, False]


def test_get_peloton_sorts_the_series_descending():
    data = pd.Series([10, 100, 50, 90], index=['d', 'a', 'c', 'b'])

    peloton = metric.get_peloton(data, factor=0.2)

    assert list(peloton.index) == ['a', 'b', 'c', 'd']
    assert peloton.tolist() == [True, True, False, False]


def test_get_peloton_with_zero_factor_keeps_only_the_maximum():
    data = pd.Series([1, 3, 3, 2])

    peloton = metric.get_peloton(data, factor=0)

    assert peloton.tolist() == [True, True, False, False]


def test_get_peloton_includes_values_exactly_on_the_threshold():
    data = pd.Series([100, 80, 79])

    peloton = metric.get_peloton(data, factor=0.2)

    assert peloton.tolist() == [True, True, False]


def test_get_peloton_with_a_full_factor_keeps_every_non_negative_value():
    data = pd.Series([5, 0, 1])

    peloton = metric.get_peloton(data, factor=1)

    assert peloton.tolist() == [True, True, True]


def test_get_peloton_of_an_empty_series_is_empty():
    data = pd.Series([], dtype='float64')

    peloton = metric.get_peloton(data, factor=0.1)

    assert peloton.tolist() == []


def test_get_peloton_holds_invariants_for_generated_series():
    for seed in range(12):
        rng = random.Random(seed)
        values = [rng.randint(1, 1000) for _ in range(rng.randint(1, 8))]
        data = pd.Series(values)
        factor = rng.choice([0, 0.05, 0.25, 0.5, 0.9])

        peloton = metric.get_peloton(data, factor=factor)
        flags = [bool(flag) for flag in peloton.tolist()]

        threshold = max(values) * (1 - factor)
        expected = sum(value >= threshold for value in values)

        assert len(flags) == len(values)
        assert sum(flags) == expected

        assert all(flags[:expected])
        assert not any(flags[expected:])

        assert sorted(peloton.index.tolist()) == list(range(len(values)))

        ordered = [values[index] for index in peloton.index]
        assert ordered == sorted(values, reverse=True)
