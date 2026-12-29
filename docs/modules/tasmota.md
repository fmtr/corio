---
weight: 550
---

# tasmota
`from corio import tasmota`

Backup and restore of one Tasmota device's configuration, driven in-process by the upstream `decode-config` script. No subprocess or intermediate file is involved.

Install:

```bash
pip install "corio[tasmota]" --upgrade
```

## Read And Write A Device

```python
from corio import tasmota

manager = tasmota.Manager("192.168.1.50")
config = manager.read()
config["FriendlyName"] = "relay-1"
manager.write(config)
```

`read` returns the decoded configuration as a dictionary. `write` encodes and uploads a configuration dictionary, returning whether the upload completed.

## Errors

When `decode-config` reports a failure without raising a Python exception, `tasmota.DecodeConfigError` is raised with its exit code and message. Output captured from the upstream script is re-emitted through `corio.logger` at the matching level.
