---
weight: 400
---

# path
`from corio import path`

`path` is one of the core modules in `corio`. It extends `pathlib.Path` and provides package-aware path resolution helpers used throughout the rest of the library.

Primary exports:

- `Path`: enhanced path object with convenience readers/writers (`json`, `yaml`, `toml`, `.env`, inferred `read_data`/`write_data`)
- `PackagePaths`: canonical package/repo metadata and path discovery
- `PackagePaths.tox_workdir`: reusable test environments under `$XDG_CACHE_HOME/corio/tox/<package>/<checkout-id>`. If `XDG_CACHE_HOME` is unset, empty or relative, Corio uses `~/.cache`. Keeping these environments out of temporary storage prevents age-based cleanup from deleting individual package files.
- `InvalidCorioRepoError`: raised when a path does not identify exactly one Corio package marker
- `AppPaths`: appdirs wrapper (`path.app` extra)

## What Is Useful Here

- `Path.read_data()` / `Path.write_data(obj)` infer serializer by suffix:
  - `.json` -> JSON
  - `.yaml` / `.yml` -> YAML
  - `.toml` -> TOML
  - `.env` -> dotenv map
  - unknown -> text
- `Path.find_up(name)` walks up parent directories for repo-root style config lookup.
- `Path.mkdirf()` is a `parents=True, exist_ok=True` convenience.
- `PackagePaths().metadata` gives strongly-typed access to `tool.corio.metadata` from package `pyproject`.
- WSL absolute Windows paths are auto-converted when running under WSL.

## Editable packages

Record editable package identifiers in `[tool.corio.metadata]`:

```toml
[tool.corio.metadata]
editables = ["<package-name>"]
```

`PackagePaths().metadata.editables` exposes the configured identifiers. When `corio pyproject` generates a pre-release project's configuration, it sets uv's prerelease policy to `if-necessary` globally and for each editable package. This prefers stable dependencies while allowing prereleases where required. For stable projects, it removes those generated prerelease settings.

## Release license

Record the license of a project in `[tool.corio.metadata]`:

```toml
[tool.corio.metadata]
license = "LGPL-3.0-or-later"
license_files = ["NOTICE", "LICENSES/Apache-2.0.txt"]
```

`license` defaults to `Apache-2.0`. `license_files` lists notice and license files beyond the repository's main `LICENSE`, such as the terms of third-party code the project carries. When `corio pyproject` enriches a project's configuration, it writes `license` to the project table and sets `license-files` to the main license followed by the configured files, so the notices reach the built distribution rather than only the source tree.

## Examples

```python
from corio import Path

path = Path("settings.yaml")
config = path.read_data()  # same as read_yaml() here

out = Path("build/runtime.toml")
out.parent.mkdirf()
out.write_data({"name": "corio", "enabled": True})
runtime = out.read_data()
```

```python
from corio import PackagePaths

paths = PackagePaths()
print(paths.repo)
print(paths.metadata.version)
print(paths.metadata.description)
```

```python
from corio import Path

path_project = Path.cwd().find_up("pyproject.toml")
print(path_project)
```

## Serializer Methods

`Path` also exposes explicit methods when you do not want extension inference:

- `read_json()` / `write_json()`
- `read_yaml()` / `write_yaml()`
- `read_toml()` / `write_toml()`
- `read_env()` / `write_env()`

