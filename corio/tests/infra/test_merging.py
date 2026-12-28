import random
from copy import deepcopy

from corio.merging import merge


def test_merge_combines_nested_dictionaries_recursively():
    left = {'a': 1, 'nested': {'x': 1, 'keep': 'left'}}
    right = {'b': 2, 'nested': {'x': 2, 'added': 'right'}}

    merged = merge(left, right)

    assert merged == {
        'a': 1,
        'b': 2,
        'nested': {'x': 2, 'keep': 'left', 'added': 'right'},
    }


def test_merge_accepts_more_than_two_dictionaries():
    merged = merge({'a': 1}, {'b': 2}, {'nested': {'x': 1}}, {'nested': {'y': 2}})

    assert merged == {'a': 1, 'b': 2, 'nested': {'x': 1, 'y': 2}}


def test_merge_of_a_single_dictionary_returns_it_unchanged():
    data = {'a': 1}

    assert merge(data) is data


def test_merge_appends_lists_from_later_dictionaries():
    merged = merge({'items': [1, 2]}, {'items': [3]})

    assert merged == {'items': [1, 2, 3]}


def test_merge_mutates_the_first_dictionary():
    left = {'a': 1}
    right = {'b': 2}

    merged = merge(left, right)

    assert merged is left
    assert left == {'a': 1, 'b': 2}


def make_data(rng: random.Random, depth: int) -> dict:
    data = {}
    for key in rng.sample(['a', 'b', 'c', 'd'], rng.randint(1, 4)):
        if depth < 2 and rng.random() < 0.5:
            data[key] = make_data(rng, depth + 1)
        else:
            data[key] = rng.choice(['x', 'y', 1, 2])

    return data


def test_merge_holds_invariants_for_generated_dictionaries():
    for seed in range(12):
        rng = random.Random(seed)
        left = make_data(rng, 0)
        right = make_data(rng, 0)

        merged = merge(deepcopy(left), deepcopy(right))

        assert set(merged) == set(left) | set(right)

        for key in set(left) | set(right):
            if key not in right:
                assert merged[key] == left[key]
            elif key not in left:
                assert merged[key] == right[key]
            elif isinstance(left[key], dict) and isinstance(right[key], dict):
                assert set(merged[key]) == set(left[key]) | set(right[key])
            else:
                assert merged[key] == right[key]
