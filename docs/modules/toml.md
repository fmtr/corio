---
weight: 570
---

# toml
`from corio import toml`

TOML parsing and serialization helpers.

Reading uses the standard library and needs no extra. Writing uses `tomlkit`, which the `toml.write` extra installs:

```bash
pip install "corio[toml.write]" --upgrade
```

```python
from corio import Path, toml

data = Path("config.toml").read_data()
toml.ensure_table(data, ("server",))["port"] = 5353
Path("config.toml").write_data(data)
```

`Path.read_data()` and `Path.write_data()` select these helpers from the file suffix, so `from_toml()` and `to_toml()` are only needed when working with TOML text directly.

`get_table` returns a nested table by key path, or `None` when a key is missing or does not hold a table. `ensure_table` creates any missing tables along the path and returns the table.
