---
weight: 540
---

# tabular
`from corio import tabular`

Tabular data helpers built on pandas.

Install: `pip install "corio[tabular]" --upgrade`

`tabular.Table` (also bound as `tabular.DataFrame`) and `tabular.Series` are the pandas types, `tabular.nan` is the missing-value sentinel, and `CONCAT_VERTICALLY` and `CONCAT_HORIZONTALLY` are the concat axes. `normalize_nan` replaces every missing-value variant (`pd.NA`, `None`, and `NaN`) with one value.

## Diffing Two Tables

```python
from corio import tabular

diff = tabular.Differ(before, after).get_diff()
```

`Differ` aligns the rows and columns of both frames and simplifies their datatypes through a JSON round-trip before diffing the resulting dictionaries with DeepDiff.
