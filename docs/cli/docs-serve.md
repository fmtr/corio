---
weight: -9
---

# corio docs serve

Serve a project's MkDocs documentation locally with live reload.

```bash
corio docs serve
```

Run the command from the repository root of a Corio-managed project. Corio generates the MkDocs configuration in memory, so the repository does not need an `mkdocs.yml`.

## What It Does

1. Resolves the project from the current directory.
2. Builds the documentation configuration used by the release tooling.
3. Starts `mkdocs serve` with live reload on `0.0.0.0`.

## Port

The server listens on port 8180 plus the project's configured port from `[tool.corio.metadata]`. For `corio` itself (`port = 0`), the site is served on port 8180.

## Example

```bash
cd ~/dev/corio
uvx --from "corio[infra]" corio docs serve
```
