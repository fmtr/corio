---
weight: -8
---

# corio test

Run a project's tox test environments through its release tooling.

```bash
corio test
```

## Options

| Option | Default | Purpose |
| --- | --- | --- |
| `--name NAME` | Current directory name | Project to test. |

## What It Does

1. Resolves the project by name.
2. Reads the tox environments from `[tool.tox]` in the project metadata.
3. Runs each environment via `uvx tox`.

The command exits non-zero when any environment fails. Dependency resolution failures are retried for up to ten minutes, which keeps long-lived CI runners usable while indexes are warming.

## Example

```bash
uvx --from "corio[infra]" corio test --name myproject
```
