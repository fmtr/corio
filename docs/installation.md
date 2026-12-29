---
weight: -9
---

# Installation

`corio` is published on PyPI. Install the base package, then add the extras that match the modules you use.

=== "pip"

    ```bash
    pip install corio
    ```

=== "uv"

    ```bash
    uv add corio
    ```

## Extras

Most `corio` functionality lives behind optional extras, so the base install stays small. Add as many extras as your project needs; the [Modules Overview](modules/index.md) table lists the extra required by each module.

=== "pip"

    ```bash
    pip install "corio[dm,http,api]"
    ```

=== "uv"

    ```bash
    uv add "corio[dm,http,api]"
    ```

Extras with a dotted name, such as `api.mcp`, `db.search`, and `toml.write`, are quoted the same way:

```bash
pip install "corio[api.mcp]"
```

## One-shot Commands

The distribution also provides the `corio` command. The command itself needs the `cli` extra, and most subcommands need the extras of the modules they drive, such as `infra` for the release tooling. `uvx` can assemble that environment for a single run:

```bash
uvx --from "corio[infra]" corio test
```

See the [CLI reference](cli/index.md) for the subcommands and the extras each requires.

## Next Steps

- Follow the [Quick Start](quick-start.md) for a first end-to-end usage example.
- Browse the [Modules Overview](modules/index.md) to find the right import and extra.
