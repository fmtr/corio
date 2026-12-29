---
weight: -7
---

# corio pyproject

Apply release metadata and version increments to a project's pyproject files.

```bash
corio pyproject
```

Run the command from the repository root of a Corio-managed project.

## What It Does

1. Resolves the project from the current directory and sets the pinned version to the next computed release.
2. Enriches the `[project]` table: name, version, description, keywords, readme, authors, license, and license files.
3. Regenerates `dependencies` and `optional-dependencies` from `[tool.corio.dependencies]`, along with scripts, package data, and the tox environment list.
4. Refreshes `uv.lock` when one is present.

The generated sections are derived from Corio metadata, so hand-editing them is unnecessary; edit `[tool.corio]` instead and re-run the command.

## Example

```bash
cd ~/dev/myproject
uvx --from "corio[infra]" corio pyproject
```
