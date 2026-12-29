---
weight: 280
---

# jsn
`from corio import jsn`

JSON serializer/deserializer helpers with human-readable defaults.

```python
from datetime import date

from corio import jsn

text = jsn.to_json({"name": "café", "on": date(2026, 1, 2)})
data = jsn.from_json(text)
```

`to_json` indents its output, keeps non-ASCII text readable, and serializes dataclasses, dates, datetimes, and paths; other unsupported values raise `TypeError`. `Path.read_json()` and `Path.write_json()` use these helpers, so `.json` files follow the same rules.
