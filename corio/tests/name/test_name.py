import pytest

from corio import name, rand


@pytest.mark.parametrize('seed, separator', [(5, ':'), (19, '::'), (41, ' / ')])
def test_name_formats_the_selected_pair(seed, separator):
    with rand.temporary_seed(seed):
        left, right = name.get(sep=None)
    assert left in name.get_left()
    assert right in name.get_right()
    with rand.temporary_seed(seed):
        assert name.get(sep=separator) == left + separator + right
