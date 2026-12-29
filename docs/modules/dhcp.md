---
weight: 110
---

# dhcp
`from corio import dhcp`

DHCP lease parsing and retrieval.

Install:

```bash
pip install "corio[dhcp]" --upgrade
```

`dhcp.Lease` is a frozen dataclass holding `expiry`, `mac`, `ip`, `hostname`, and an optional `client_id`. Lease text uses the usual one-lease-per-line format: expiry, MAC, IP, hostname, then an optional client identifier.

## Parse Lease Text

```python
from corio import Path, dhcp

text = Path("dhcp.leases").read_text()
for lease in dhcp.Lease.from_leases(text):
    print(lease.hostname, lease.ip, lease.mac)
```

`from_leases` returns an `ilist`, so the result can be indexed by field for lookups:

```python
leases = dhcp.Lease.from_leases(text)
by_mac = leases.mac
print(by_mac["aabbccddeeff"].hostname)
```

## Fetch Leases Over HTTP

`from_url` retrieves the same lease text from a device endpoint and parses it:

```python
leases = await dhcp.Lease.from_url("http://router.example/dhcp.leases")
```

A non-2xx response raises `httpx.HTTPStatusError`.
