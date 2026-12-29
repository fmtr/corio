---
weight: -4
---

# corio infra release

Run the full release workflow for a project in the Corio dev repository.

```bash
corio infra release --name myproject
```

## Options

| Option | Default | Purpose |
| --- | --- | --- |
| `--name NAME` | Required | Project directory under the dev repository root. |
| `--pinned X.Y.Z` | Computed next version | Force the released version. |
| `--pre` | Off | Mark the release as a pre-release. |
| `--no-release` | Off | Run the workflow without publishing. |

## What It Does

1. Resolves the project at `<dev-repo>/<name>`, selecting the Python or Berry project type from its metadata files.
2. Runs the release workflow: version increments, pyproject enrichment, tests, documentation, and packaging.
3. Publishes the results unless `--no-release` is given.

!!! warning

    Without `--no-release`, this command publishes packages and documentation. Use `--no-release` first when validating a release.

## Example

```bash
cd ~/dev/corio
uvx --from "corio[infra]" corio infra release --name myproject --no-release
```

See [infra](../modules/infra.md) for the underlying module.
