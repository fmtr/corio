from deepmerge import always_merger
from functools import reduce


def merge[K, V](*data: dict[K, V]) -> dict[K, V]:
    """

    Merges multiple data dictionaries/objects recursively.

    """
    merged = reduce(always_merger.merge, data)
    return merged
