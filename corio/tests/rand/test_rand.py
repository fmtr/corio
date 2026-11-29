import random

import pytest

from corio import rand


def test_temporary_seed_resumes_outer_sequence_after_exception():
    reference = random.Random(31)
    with rand.temporary_seed(31):
        assert random.random() == reference.random()
        with pytest.raises(ArithmeticError), rand.temporary_seed(42):
            assert random.random() == random.Random(42).random()
            raise ArithmeticError
        assert random.random() == reference.random()


@pytest.mark.parametrize('weights, expected', [((0, 3), 'blue'), ((7, 0), 'red')])
def test_zero_weight_is_never_selected(weights, expected):
    choices = tuple(zip(('red', 'blue'), weights))
    with rand.temporary_seed(18):
        assert rand.choices_w(*choices, k=12) == [expected] * 12
        assert rand.choice_w(*choices) == expected


@pytest.mark.parametrize('draw, probability, expected', [
    (0.0, 0.0, False), (0.25, 0.5, True), (0.75, 0.5, False), (0.999999, 1.0, True),
])
def test_prob_threshold(monkeypatch, draw, probability, expected):
    monkeypatch.setattr(rand.random, 'random', lambda: draw)
    assert rand.prob(probability) is expected


@pytest.mark.parametrize('lower, upper', [(5, 5), (0, 9), (1, 1000), (0.1, 0.4), (0.0, 0.01)])
def test_rand_log10_stays_in_range(lower, upper):
    with rand.temporary_seed(13):
        for _ in range(32):
            value = rand.rand_log10(lower, upper)
            assert lower <= value <= upper
            if isinstance(lower, int):
                assert isinstance(value, int)


@pytest.mark.parametrize('bounds', [(-1, 10), (-2, -1), (-1, -1)])
def test_rand_log10_rejects_negative_bounds(bounds):
    with pytest.raises(ValueError):
        rand.rand_log10(*bounds)
