import json

import pytest
from pydantic import BaseModel, ValidationError

from corio.iterator import ilist
from corio.path import Path


class Container(BaseModel):
    items: ilist[int]
    path: Path


def test_ilist_field_accepts_a_plain_list():
    container = Container(items=[1, 2, 3], path='/tmp/data')

    assert isinstance(container.items, ilist)
    assert list(container.items) == [1, 2, 3]


def test_ilist_field_accepts_an_ilist_instance():
    original = ilist([4, 5])

    container = Container(items=original, path='/tmp/data')

    assert list(container.items) == [4, 5]


def test_ilist_field_rejects_non_iterable_input():
    with pytest.raises(ValidationError):
        Container(items=7, path='/tmp/data')


def test_ilist_field_serializes_back_to_a_list():
    container = Container(items=[1, 2], path='/tmp/data')

    assert container.model_dump()['items'] == [1, 2]
    assert json.loads(container.model_dump_json())['items'] == [1, 2]


def test_ilist_field_keeps_the_item_type_unchecked_by_default():
    container = Container.model_construct(items=ilist(['a']), path='/tmp/data')

    assert container.model_dump()['items'] == ['a']


def test_path_field_accepts_a_string():
    container = Container(items=[], path='/tmp/data')

    assert isinstance(container.path, Path)
    assert str(container.path) == '/tmp/data'


def test_path_field_accepts_a_path_instance():
    original = Path('/tmp/data')

    container = Container(items=[], path=original)

    assert container.path is original


def test_path_field_rejects_non_string_input():
    with pytest.raises(ValidationError):
        Container(items=[], path=7)


def test_path_field_serializes_to_a_string():
    container = Container(items=[], path='/tmp/data')

    assert container.model_dump()['path'] == '/tmp/data'
    assert json.loads(container.model_dump_json())['path'] == '/tmp/data'
