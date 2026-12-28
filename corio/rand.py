"""

Additional random choice and number functions, mostly useful for data augmentation.

"""
import contextlib
import math
import multiprocessing
import random
from collections.abc import Iterator
from functools import lru_cache
from os import getpid
from typing import Any
from random import choices, seed


@contextlib.contextmanager
def temporary_seed(seed: int = 0) -> Iterator[None]:
    """

    Temporarily set random seed and revert

    """
    state = random.getstate()
    random.seed(seed)
    try:
        yield
    finally:
        random.setstate(state)


def choices_w(*data: tuple[Any, float], k: int = 1) -> list:
    """

    Allow choices and weights to be set in a more intuitive manner.

    """
    population, weights = list(zip(*data))
    return choices(population, weights, k=k)


def choice_w(*data: tuple[Any, float]):
    """

    Singleton version of choices_w.

    """
    return choices_w(*data, k=1)[0]


@lru_cache
def set_seed_mp_pid() -> None:
    """

    Set the random seed to be the process ID, to ensure subprocesses don't create identical randoms

    """
    if multiprocessing.parent_process():
        seed(getpid())


def prob(p=0.5) -> bool:
    """

    Return `True` with probability `p` and `False` otherwise.

    """
    return random.random() < float(p)


def rand_log10(lower, upper) -> float|int:
    """

    Generate a random number within a specified range on a logarithmic scale

    """
    if lower < 0 or upper < 0:
        raise ValueError('Only positives are implemented.')
    if lower == upper:
        return lower

    shift = max(1 - lower, 0)
    exponent = random.uniform(math.log10(lower + shift), math.log10(upper + shift))
    number = min(upper, max(lower, 10 ** exponent - shift))
    if isinstance(lower, int) and isinstance(upper, int):
        return round(number)
    return number
