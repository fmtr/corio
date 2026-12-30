---
weight: 90
---

# db
`from corio import db`

Database helper package namespace.

- Base namespace uses `db`.
- Document-model integrations use `db.document`.

## Authenticate a document database

`db.document.Client` connects without credentials by default. Pass `username` and `password`, plus `auth_source` when the authentication database is not `admin`:

```python
from corio import env
from corio.db import document

client = document.Client(
    "library",
    username="reader",
    password=env.get("MONGO_PASSWORD"),
    auth_source="auth_db",
    documents=[Book],
)
await client.connect()
```

The credentials are handed to PyMongo as connection options, so they never enter the connection URI. Without `auth_source`, PyMongo authenticates against `admin`.

!!! warning "Keep the password outside the source tree"

    `Client.uri` stays credential-free and the client logs only that URI, so a password never reaches log spans or the client representation. Read it from the environment or a secret store instead of committing it.

Supplying only one half of the credential pair is rejected by the driver with `pymongo.errors.ConfigurationError` while the client is being constructed.

## Remote embeddings

`EmbedderClient` posts an `EmbedRequest` to `/embed` with the same JSON fields as before: `texts`, `is_multi` and `max_length`. Both types are in `corio.db.search.embedder`.

Catch `EmbeddingBusyError` from that module when indexing or semantic search is optional. The client raises it only for HTTP 503 with `X-Compute-Error: embedding_busy`. Other HTTP failures propagate normally.

## Search chunk retrieval

`corio.db.search.document.Document.get_chunks` accepts an optional Qdrant `Filter` as `runtime_filter`. Corio ANDs it with the document ID and chunk-index conditions. Use it when several logical collections share one physical Qdrant collection; filtering by the logical collection ID keeps chunk retrieval scoped to the requested collection.


