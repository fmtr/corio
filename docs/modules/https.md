---
weight: 220
---

# https
`from corio import https`

Instrumented HTTP client helpers with retries.

Install: `pip install "corio[http]" --upgrade`

Also exported at top level: `from corio import Client`.

A client takes `timeout` and `retries` keyword arguments, defaulting to a 10 second timeout and 10 retry attempts.

