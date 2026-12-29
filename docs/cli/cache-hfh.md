---
weight: -6
---

# corio cache_hfh

Cache Hugging Face repositories listed in a JSON configuration file.

```bash
corio cache_hfh --config ./hfh.json
```

!!! note

    The subcommand name uses an underscore: `cache_hfh`.

## Options

| Option | Required | Purpose |
| --- | --- | --- |
| `--config PATH` | Yes | JSON file with a list of repository entries. |
| `--token VALUE` | No | Hugging Face token, either a literal value or a path to a token file. Sets `HF_TOKEN`. |

## Configuration

Each entry names a `repo_id`, a `function` (currently `snapshot_download`), an optional `revision` (default `main`), and any additional keyword arguments passed to the function. The example below uses a public repository; private or gated repositories require `--token`:

```json
--8<--
docs/examples/hfh.example.json
--8<--
```

## Behavior

Repositories are cached in order. A failed download is retried every 30 seconds until it succeeds, which makes the command suitable for unreliable networks and cold mirrors.
