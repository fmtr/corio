---
weight: 120
---

# dm
`from corio import dm`

`dm` provides the data modelling layer built on Pydantic, with utilities aimed at robust parsing and schema ergonomics.

Highlights:

- `Field`: reusable field definitions with optional auto-defaulting and title/description templating
- `Base`: model base that can aggregate `FIELDS` declarations across inheritance
- `to_df`: quick conversion to tabular representation (`tabular` extra needed there)

Install:

```bash
pip install "corio[dm]" --upgrade
```

## Typical Model Pattern

```python
from corio import dm


class User(dm.Base):
    id: int
    name: str


user = User.model_validate_json('{"id": 1, "name": "Ada"}')
```

## Field Class Pattern

`dm.Field` is useful when you want reusable field components across multiple models:

```python
from corio import dm


class FieldName(dm.Field):
    ANNOTATION = str
    DESCRIPTION = "Human-readable user name."


class User(dm.Base):
    FIELDS = [FieldName]
    id: int
```

## Tabular Output

`to_df` returns a pandas DataFrame, so the `tabular` extra must be installed. On a model instance it produces one row, with nested models flattened into their own columns:

```python
from corio import dm


class Inner(dm.Base):
    size: int


class Outer(dm.Base):
    id: int
    inner: Inner


Outer(id=1, inner=Inner(size=3)).to_df()
```

The frame above has the columns `id` and `inner_size`. `to_df_empty` builds a single row of nulls from the model fields, which is useful for headers-only frames.

`dm.Root` models hold a list, so their `to_df` writes one row per item:

```python
class Items(dm.Root[list[User]]):
    pass


Items([User(id=1, name="Ada"), User(id=2, name="Grace")]).to_df()
```

## CLI Integration

`dm.Base` provides data modelling without CLI execution. For settings and CLI subcommands, use the dedicated bases in
[`sets`](sets.md): `sets.Base` for a CLI entrypoint and `sets.SubCommand` for models that dispatch nested commands.
