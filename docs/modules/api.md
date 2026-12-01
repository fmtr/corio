# api
`from corio import api`

`api` provides a lightweight FastAPI base where endpoints are defined as classes.

Main pieces:

- `endpoint.Base`: base endpoint contract (`run`)
- `endpoint.API`: class-based HTTP endpoint with registration helpers
- `endpoint.MCP`: class-based MCP endpoint with tool registration helpers
- `endpoint.Tool`: MCP tool endpoint
- `endpoint.Prompt`: MCP prompt endpoint
- `endpoint.Resource`: MCP resource endpoint
- `Base`: app bootstrap, endpoint registration, child API mounting, and uvicorn launch helpers

Install:

```bash
pip install "corio[api]" --upgrade
```

## Typical Endpoint Pattern

```python
from __future__ import annotations

from corio import api


class HealthApi(api.Base):
    TITLE = "Health API"
    
    @property
    def ENDPOINTS(self):
        return [Health]

    @property
    def TRANSFORMS(self):
        return []


class Health(api.endpoint.API):
    """Service health."""

    PATH = "/health"
    TAGS = "status"

    async def run(self):
        return {"ok": True}
```

Run with the class defaults using `HealthApi.launch()`, or override settings for one instance:

```python
HealthApi.launch(host="127.0.0.1", port=8081)
```

The constructor, `launch`, and `launch_async` accept `title`, `host`, and `port`. Each defaults to its corresponding class setting. The default host is now `127.0.0.1` (loopback only). To listen on all IPv4 interfaces as before, pass `host="0.0.0.0"`. Pass `port=0` to let the OS choose an available port.

The launch message shows the API URL and marks loopback listeners as “this machine only.” IPv6 URLs use brackets, for example `http://[::1]:8081/`.

## Real-World Usage Pattern (generalized)

Sibling repos commonly:

- subclass `api.Base`
- keep endpoint class list in `ENDPOINTS` (can include `api.endpoint.API` and `api.endpoint.MCP`)
- keep MCP transform class list in `TRANSFORMS` (each class is initialized with `self.mcp`)
- attach tags per feature area (`cache`, `blocking`, `documents`, etc.)
- mount child APIs using `children` when composing a larger API surface

## Notes

- `Base` instruments FastAPI via `corio.logs`.
- In dev mode, exception handling is configured to re-raise for easier debugging.
- Endpoints register as GET routes.
- MCP endpoint classes register tools via `self.mcp.tool(...)`.
- Default endpoint path is `/{endpoint_class_name_lower}` unless `PATH` is overridden.
