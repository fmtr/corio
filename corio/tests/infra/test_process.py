from collections.abc import Callable
from typing import get_type_hints

from corio.process import ContextProcess


def test_process_constructor_annotations_resolve():
    # Force evaluation even on Python 3.14, where import alone can hide missing names.
    assert get_type_hints(ContextProcess.__init__)["func"] is Callable
