import random

import numpy as np
import pandas as pd
import pytest

from corio import datatype, dm, tabular


def test_table_aliases_expose_the_pandas_types():
    assert tabular.Table is pd.DataFrame
    assert tabular.DataFrame is pd.DataFrame
    assert tabular.Series is pd.Series
    assert tabular.nan is np.nan
    assert (tabular.CONCAT_HORIZONTALLY, tabular.CONCAT_VERTICALLY) == (1, 0)


def test_normalize_nan_replaces_every_missing_variant_by_default():
    df = pd.DataFrame({'value': [1, None, np.nan, pd.NA]})
    normalized = tabular.normalize_nan(df)

    assert normalized['value'].isna().tolist() == [False, True, True, True]


def test_normalize_nan_replaces_missing_values_with_the_given_value():
    df = pd.DataFrame({'value': [1, None, np.nan, pd.NA]})
    normalized = tabular.normalize_nan(df, value=0)

    assert normalized['value'].tolist() == [1, 0, 0, 0]


def test_differ_reports_no_diff_for_identical_tables():
    left = pd.DataFrame({'id': [1, 2], 'value': ['a', 'b']})
    right = left.copy()

    diff = tabular.Differ(left, right).get_diff()

    assert not diff


def test_differ_reports_changed_cells():
    left = pd.DataFrame({'id': [1, 2], 'value': ['a', 'b']})
    right = left.copy()
    right.loc[1, 'value'] = 'c'

    diff = tabular.Differ(left, right).get_diff()

    changed = diff['values_changed']
    assert len(changed) == 1
    assert next(iter(changed.values()))['new_value'] == 'c'


def test_differ_normalizes_missing_rows_and_columns():
    left = pd.DataFrame({'id': [1], 'left_only': ['x']})
    right = pd.DataFrame({'id': [1, 2], 'right_only': ['y', 'z']})

    differ = tabular.Differ(left, right)

    assert differ.cols == ['id', 'left_only', 'right_only']
    assert differ.rows == [0, 1]
    assert set(differ.left.columns) == set(differ.cols)
    assert set(differ.right.columns) == set(differ.cols)
    left_only = list(differ.left['left_only'])
    right_only = list(differ.right['right_only'])

    assert left_only[0] == 'x' and pd.isna(left_only[1])
    assert right_only == ['y', 'z']
    assert len(differ.left) == len(differ.right) == 2


def test_differ_processes_are_json_normalized_tables():
    left = pd.DataFrame({'id': [1], 'value': ['a']})
    right = pd.DataFrame({'id': [1], 'value': ['a']})

    differ = tabular.Differ(left, right)

    for processed in differ.dfs:
        assert isinstance(processed, pd.DataFrame)
        assert list(processed.columns) == ['id', 'value']


def test_differ_diffing_is_symmetric_for_generated_tables():
    columns = ['alpha', 'beta', 'gamma']

    for seed in range(12):
        rng = random.Random(seed)
        rows = rng.randint(1, 4)
        left = pd.DataFrame(
            {
                column: [rng.choice(['a', 'b', 'c']) for _ in range(rows)]
                for column in columns
            }
        )
        right = left.copy()
        targets = rng.sample([(row, column) for row in range(rows) for column in columns], k=rng.randint(0, rows))
        for row, column in targets:
            right.loc[row, column] = 'z'

        diff = tabular.Differ(left, right).get_diff()
        changed = diff.get('values_changed', {})

        assert len(changed) == len(targets)

        mirrored = tabular.Differ(right.copy(), left.copy()).get_diff()
        assert len(mirrored.get('values_changed', {})) == len(targets)


class Item(dm.Base):
    id: int
    name: str


class Inner(dm.Base):
    size: int


class Outer(dm.Base):
    id: int
    inner: Inner


def test_to_df_uses_model_rows_and_indexes_the_id_column():
    df = dm.to_df(Item(id=1, name='a'), Item(id=2, name='b'))

    assert list(df.index) == [1, 2]
    assert list(df.columns) == ['name']
    assert df['name'].tolist() == ['a', 'b']


def test_to_df_wraps_scalars_in_the_named_value_column():
    df = dm.to_df('a', 'b')

    assert list(df.columns) == ['value']
    assert df['value'].tolist() == ['a', 'b']

    named = dm.to_df(1, 2, name_value='number')

    assert list(named.columns) == ['number']
    assert named['number'].tolist() == [1, 2]


def test_to_df_mixes_models_and_scalars():
    df = dm.to_df(Item(id=1, name='a'), 'fallback')

    assert df['name'].tolist()[0] == 'a'
    assert pd.isna(df['name'].tolist()[1])
    assert pd.isna(df['value'].tolist()[0])
    assert df['value'].tolist()[1] == 'fallback'


def test_model_to_df_flattens_nested_fields():
    df = Outer(id=1, inner=Inner(size=3)).to_df()

    assert list(df.columns) == ['id', 'inner_size']
    assert df.iloc[0]['inner_size'] == 3


def test_model_to_df_empty_is_a_single_null_row():
    df = Item.to_df_empty()

    assert list(df.columns) == ['id', 'name']
    assert df.shape == (1, 2)
    assert df.isna().all().all()


class Items(dm.Root[list[Item]]):
    pass


def test_root_to_df_writes_each_item_as_a_row():
    df = Items([Item(id=1, name='a'), Item(id=2, name='b')]).to_df()

    assert df['id'].tolist() == [1, 2]
    assert df['name'].tolist() == ['a', 'b']


def test_is_nan_uses_pandas_when_installed():
    assert datatype.is_nan(np.nan)
    assert datatype.is_nan(pd.NA)
    assert datatype.is_nan(None)
    assert not datatype.is_nan(0)
    assert not datatype.is_nan('')


def test_is_none_covers_none_and_every_nan_variant():
    assert datatype.is_none(None)
    assert datatype.is_none(np.nan)
    assert datatype.is_none(pd.NaT)
    assert not datatype.is_none(0)


def test_none_else_substitutes_only_missing_values():
    assert datatype.none_else(None, 'x') == 'x'
    assert datatype.none_else(np.nan, 'x') == 'x'
    assert datatype.none_else(0, 'x') == 0
    assert datatype.none_else('', 'x') == ''
