import random
from os import getpid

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


def test_rand_log10_equal_bounds_return_the_bound():
    assert rand.rand_log10(7, 7) == 7
    assert rand.rand_log10(2.5, 2.5) == 2.5


@pytest.mark.parametrize('seed', range(12))
def test_rand_log10_seeded_bounds_and_types_invariant(seed):
    rng = random.Random(seed)
    lower = rng.choice([0, 1, 3, 0.25, 1.5])
    upper = lower + rng.choice([0, 1, 10, 250.5])

    with rand.temporary_seed(seed):
        for _ in range(20):
            value = rand.rand_log10(lower, upper)
            assert lower <= value <= upper
            if isinstance(lower, int) and isinstance(upper, int):
                assert isinstance(value, int)
            else:
                assert isinstance(value, float)


@pytest.mark.parametrize('seed', range(8))
def test_weighted_choice_invariants(seed):
    rng = random.Random(seed)
    weights = [rng.choice([0, 0, 1, 2, 5]) for _ in range(4)]
    population = [f"o{i}" for i in range(4)]
    data = tuple(zip(population, weights))

    if not any(weights):
        with pytest.raises(ValueError):
            rand.choices_w(*data, k=3)
        return

    with rand.temporary_seed(seed):
        drawn = rand.choices_w(*data, k=25)
        assert len(drawn) == 25
        assert set(drawn) <= set(population)
        assert set(drawn) <= {item for item, weight in data if weight}
        single = rand.choice_w(*data)
        assert single in population

    with rand.temporary_seed(seed):
        again = rand.choices_w(*data, k=25)
    assert again == drawn


def test_choices_w_rejects_zero_total_weight():
    with pytest.raises(ValueError):
        rand.choices_w(("a", 0.0), ("b", 0.0), k=4)


def test_choices_w_returns_k_items_and_supports_single_entry():
    with rand.temporary_seed(2):
        assert len(rand.choices_w(("only", 3.0), k=6)) == 6
        assert rand.choices_w(("only", 3.0)) == ["only"]


def test_prob_boundaries():
    with rand.temporary_seed(4):
        assert all(rand.prob(0.0) is False for _ in range(50))
        assert all(rand.prob(1.0) is True for _ in range(50))


def test_prob_accepts_non_float_probabilities():
    with rand.temporary_seed(9):
        assert rand.prob("0.0") is False
        assert rand.prob("1.0") is True


class FakeParent:
    pass


def test_set_seed_mp_pid_seeds_only_child_processes(monkeypatch):
    rand.set_seed_mp_pid.cache_clear()
    monkeypatch.setattr(rand.multiprocessing, "parent_process", lambda: None)
    rand.set_seed_mp_pid()

    unseeded = random.getstate()
    rand.set_seed_mp_pid.cache_clear()
    monkeypatch.setattr(rand.multiprocessing, "parent_process", lambda: FakeParent())
    rand.set_seed_mp_pid()

    assert random.getstate() == random.Random(getpid()).getstate()
    assert random.getstate() != unseeded


def test_set_seed_mp_pid_is_cached_per_process(monkeypatch):
    rand.set_seed_mp_pid.cache_clear()
    monkeypatch.setattr(rand.multiprocessing, "parent_process", lambda: FakeParent())
    rand.set_seed_mp_pid()

    random.random()
    advanced = random.getstate()
    rand.set_seed_mp_pid()

    assert random.getstate() == advanced
