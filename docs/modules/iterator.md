---
weight: 270
---

# iterator
`from corio import iterator`

Iterator and collection helpers (`ilist`, `fdict`, flattening, enlist, etc).

`ilist` supports Pydantic validation from list inputs and serializes as a regular list. Its item type is retained for typed annotations such as `ilist[MyModel]`.

## Progress-Aware Iteration

```python
from corio.iterator import Iterator

for page in Iterator(pages, total=len(pages)):
    fetch(page)
```

`Iterator` logs count, percentage, elapsed time, rate, and ETA, and closes the wrapped iterator when possible. `AsyncIterator` does the same for async iterables. Passing `total` enables the percentage and ETA stats.

## Lookups From A List

```python
from corio.iterator import ilist

servers = ilist([Server(name="dns", port=53), Server(name="api", port=8000)])
by_name = servers.name
print(by_name["dns"].port)
```

Attribute access on an `ilist` returns an `fdict` multimap keyed on that attribute. A key matching exactly one item returns the item itself; an ambiguous key raises `KeyError` unless requested as `(key, ...)`, which returns every match.

## Other Helpers

- `enlist` wraps a single value in a list and leaves lists unchanged.
- `flatten_tree` flattens nested dictionaries and lists into one level, keyed by `corio.Path` or by strings when `sep` is given.
- `dedupe`, `batched`, `rebatch`, and `chunk_data` reshape sequences.
