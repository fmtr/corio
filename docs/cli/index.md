---
weight: -7
---

# CLI

The `corio` command is built on `corio.sets`. Running it requires the `cli` extra, and each subcommand additionally needs the extras of the modules it drives, as listed below. Subcommand fields can also be supplied through environment variables with the `CORIO__` prefix.

Subcommand and option names keep underscores; kebab-case aliases are not enabled. Run any command with `--help` to see its generated options.

## Subcommands

| Command | Purpose | Extras |
| --- | --- | --- |
| [`corio docs serve`](docs-serve.md) | Serve a project's documentation locally with live reload. | `infra` |
| [`corio test`](test.md) | Run a project's tox test environments. | `infra` |
| [`corio pyproject`](pyproject.md) | Apply release metadata and version increments to pyproject files. | `infra` |
| [`corio cache_hfh`](cache-hfh.md) | Cache configured Hugging Face repositories. | `cli,hfh` |
| [`corio infra api`](infra-api.md) | Launch the infrastructure metadata API. | `infra` |
| [`corio infra release`](infra-release.md) | Run the release workflow for a project. | `infra` |

!!! note

    The release subcommands are part of Corio's own release infrastructure and expect a Corio-managed project layout. See [infra](../modules/infra.md) for the underlying module.

## One-shot Usage

```bash
uvx --from "corio[infra]" corio test --name myproject
```
