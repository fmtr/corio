---
weight: -6
---

# Modules Overview

Find modules and shared exports by what they do, how to import them, and which extras they need.

`Extra(s)` refers to `tool.corio.dependencies` in `pyproject.toml`.

| Friendly import | Extra(s) | Reference | What it does |
| --- | --- | --- | --- |
| `from corio import ai` | `ai` | [ai](ai.md) | Batch model inference requests dynamically or run them in bulk. |
| `from corio import aio` | - | [aio](aio.md) | Ensure an asyncio event loop is available. |
| `from corio import api` | `api` | [api](api.md) | Define FastAPI endpoints as classes and launch them as a service. |
| `from corio import augmentation` | `augmentation` | [augmentation](augmentation.md) | Data augmentation stub; not a full augmentation pipeline. |
| `from corio import av` | `av` | [av](av.md) | Open media and work with audio frames and resampling via PyAV. |
| `from corio import caching` | `caching` | [caching](caching.md) | Cache results on disk or use a time-aware LRU cache. |
| `from corio import dataclass` | - | [dataclass](dataclass.md) | Inspect dataclass fields and filter them by metadata. |
| `from corio import datatype` | - | [datatype](datatype.md) | Coerce booleans and check for numeric values, NaN, or optional types. |
| `from corio import db` | `db` / `db.document` | [db](db.md) | Database integrations, including authenticated document models and filtered Qdrant chunk retrieval. |
| `from corio import debug` | `debug` | [debug](debug.md) | Trace execution or drop into an interactive debug shell. |
| `from corio import dhcp` | `dhcp` | [dhcp](dhcp.md) | Parse DHCP leases from lease text or fetch them over HTTP. |
| `from corio import dm` | `dm` | [dm](dm.md) | Define Pydantic models for parsing, validating, and serializing data. |
| `from corio import docker` | `docker.client` | [docker](docker.md) | Docker client integration for infrastructure tooling. |
| `from corio import dt` | - | [dt](dt.md) | Get the current UTC time or timezone-aware datetime bounds. |
| `from corio import encrypt` | `encrypt` | [encrypt](encrypt.md) | Encrypt whole payloads or selected fields with age while preserving surrounding structure. |
| `from corio import env` | - (`env.io` for dotenv helpers) | [env](env.md) | Read environment variables as typed values, with optional dotenv support. |
| `from corio import function` | - | [function](function.md) | Repack positional and keyword arguments or build decorators for methods. |
| `from corio import google_api` | `google.api` | [google_api](google_api.md) | Authenticate Google API clients, including Gmail and YouTube. |
| `from corio import ha` | `ha` (`ha.api` for API/supervisor extras) | [ha](ha.md) | Home Assistant utilities, with optional API and Supervisor integrations. |
| `from corio import hash` | - | [hash](hash.md) | Map strings to readable hashes, integers, or values in the unit interval. |
| `from corio import hfh` | `hfh` | [hfh](hfh.md) | Cache Hugging Face models locally and find their cached paths by tag. |
| `from corio import markup` | `html` | [markup](markup.md) | Extract plain text from HTML. |
| `from corio import https` | `http` | [https](https.md) | Make sync or async HTTP requests with instrumentation and retries. |
| `from corio import import_` | - | [import](import.md) | Handle missing optional dependencies at import time. |
| `from corio import infra` | `infra` | [infra](infra.md) | Build and release Python packages and Tasmota Berry projects. |
| `from corio import inherit` | - | [inherit](inherit.md) | Wrap an existing object, overriding selected methods and delegating the rest. |
| `from corio import interface` | `interface` | [interface](interface.md) | Build Flet apps with lifecycle hooks and typed context. |
| `from corio import iterator` | - | [iterator](iterator.md) | Flatten nested iterables and reshape values into lists or dictionaries. |
| `from corio import jsn` | - | [jsn](jsn.md) | Parse JSON and serialize it with human-readable defaults. |
| `from corio import logs` | - | [logs](logs.md) | Configure application logging and export traces, metrics, and logs over OTLP. |
| `from corio import merging` | `merging` | [merging](merging.md) | Recursively merge nested data, such as layered configuration. |
| `from corio import metric` | `metric` | [metric](metric.md) | Flag pandas scores within a relative cutoff of the maximum. |
| `from corio import mqtt` | `mqtt` | [mqtt](mqtt.md) | Configure async MQTT clients and Last Will messages. |
| `from corio import name` | - | [name](name.md) | Generate memorable random two-word names. |
| `from corio import net` | - | [net](net.md) | Represent and format MAC addresses. |
| `from corio import netrc` | `netrc` | [netrc](netrc.md) | Read and update host credentials in `.netrc`. |
| `from corio import openai` | `openai.api` | [openai](openai.md) | Create an OpenAI client or get a text response from a prompt. |
| `from corio import packaging` | - | [packaging](packaging.md) | Utilities for working with Python packages. |
| `from corio import parallel` | `parallel` | [parallel](parallel.md) | Apply a function across inputs with multiple workers. |
| `from corio import path` | - (`path.app`, `path.type` for extras) | [path](path.md) | Find package roots and app directories; read or write data by file extension. |
| `from corio import patterns` | `patterns` | [patterns](patterns.md) | Rewrite values with regex-driven rules, including recursive rewrites and loop detection. |
| `from corio import pdf` | `pdf` | [pdf](pdf.md) | Extract PDF text with page, block, line, span, and bounding-box structure. |
| `from corio import plat` | - | [plat](plat.md) | Detect whether code is running in Windows Subsystem for Linux. |
| `from corio import process` | `process` | [process](process.md) | Tie a child process's lifetime to a context manager. |
| `from corio import profiling` | `profiling` | [profiling](profiling.md) | Measure elapsed runtime with `Timer`. |
| `from corio import rand` | - | [rand](rand.md) | Sample with weights or on a log scale, and temporarily seed randomness. |
| `from corio import semantic` | `semantic` | [semantic](semantic.md) | Compare embeddings and search by semantic similarity. |
| `from corio import sets` | `sets` | [sets](sets.md) | Load typed settings from CLI arguments, environment variables, dotenv, and YAML. |
| `from corio import setup` | `setup` | [setup](setup.md) | Wrap Python package setup and build tasks. |
| `from corio import spaces` | `spaces` | [spaces](spaces.md) | Launch a Spaces app by installing its package from a private index via `.netrc`. |
| `from corio.systemd import services` | `systemd` | [systemd](systemd.md) | Manage Linux services and await systemd jobs. |
| `from corio import strings` | - | [strings](strings.md) | Format and transform strings, including multiline text. |
| `from corio import tabular` | `tabular` | [tabular](tabular.md) | Work with pandas DataFrames, normalize missing values, and diff two tables. |
| `from corio import tasmota` | `tasmota` | [tasmota](tasmota.md) | Read and write Tasmota device configuration in-process. |
| `from corio import toml` | - (`toml.write` for writing) | [toml](toml.md) | Parse and serialize TOML configuration. |
| `from corio import tokenization` | `tokenization` | [tokenization](tokenization.md) | Configure and train text tokenizers. |
| `from corio import unicode` | `unicode` | [unicode](unicode.md) | Decode and normalize Unicode text. |
| `from corio import vcs` | `vcs` | [vcs](vcs.md) | Access Git repositories through `pygit2`. |
| `from corio import version` | - | [version](version.md) | Parse semantic version strings. |
| `from corio import webhook` | `webhook` | [webhook](webhook.md) | Send webhook requests through Corio's HTTP client. |
| `from corio import yml` | `yaml` | [yml](yml.md) | Read and write YAML and YAMLScript. |
| `from corio import youtube` | `youtube` | [youtube](youtube.md) | Fetch YouTube metadata and download audio streams. |
| `from corio import Path, PackagePaths, AppPaths` | - (`path.app` for `AppPaths`) | [path](path.md) | Read and write structured files, locate package roots, or resolve app directories. |
| `from corio import logger, Configurer` | - | [logs](logs.md) | Use the default logger or configure logging and telemetry for a package. |
| `from corio import Constants` | - | [path](path.md) | Reuse defaults for encoding, date formats, serialization, and environment keys. |
| `from corio import Client` | `http` | [https](https.md) | Make synchronous HTTP requests with retries and instrumentation. |
| `from corio import Timer` | `profiling` | [profiling](profiling.md) | Measure elapsed time for a code block. |
| `from corio import ContextProcess` | `process` | [process](process.md) | Manage a child process within a context block. |
| `from corio import merge` | `merging` | [merging](merging.md) | Recursively combine nested data, such as layered configs. |
| `from corio.shell import Expression, arg, ex, shell, val` | - | [shell commands](shell.md) | Compose shell expressions using a DSL and render them as quoted text or argument lists. |
