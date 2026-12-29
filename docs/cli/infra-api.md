---
weight: -5
---

# corio infra api

Launch the infrastructure metadata API, an HTTP service that drives Corio's release automation.

```bash
corio infra api
```

## Endpoints

Project names are validated against the directories under the configured dev repository root.

| Path | Purpose |
| --- | --- |
| `/{name}/release` | Run a project's release workflow. |
| `/{name}/release-documentation` | Rebuild and release a project's documentation. |
| `/{name}/pre-version` | Return the next pre-release version, or nothing if already pre-releasing. |

## Port and Docs

The service listens on port 8000 plus the project's configured port from `[tool.corio.metadata]`; for `corio` itself (`port = 0`) that is port 8000. Interactive documentation is served at `/`.

## Example

```bash
cd ~/dev/corio
uvx --from "corio[infra]" corio infra api
```

See [infra](../modules/infra.md) for the underlying module.
