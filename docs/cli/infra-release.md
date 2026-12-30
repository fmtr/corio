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

## Project links

Publishing checks GitHub repository visibility before changing versions or committing. Public repositories require `SHLINK_API_KEY`. Corio creates or repairs the project links on `fmtr.link` and attaches the repository name as a tag. A failed visibility check or project link update stops the release before publication.

Python releases replace `[project.urls]` with Homepage, Documentation, Source and Issues. Public repositories use `/{project}`, `/{project}/doc`, `/{project}/source` and `/{project}/issues`. Private and internal repositories use direct GitHub and GitHub Pages URLs without contacting the link service. PyPI settings control publication, not link selection.

Public Berry releases also update `/{project}/download` after publishing the `.tapp` asset and documentation. A failure here does not undo publication. Berry manifests do not need link settings.

Sync and `--no-release` leave project links untouched.

## Example

```bash
cd ~/dev/corio
uvx --from "corio[infra]" corio infra release --name myproject --no-release
```

See [infra](../modules/infra.md) for the underlying module.
