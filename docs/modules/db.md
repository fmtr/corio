---
weight: 90
---

# db
`from corio import db`

Database helper package namespace.

- Base namespace uses `db`.
- Document-model integrations use `db.document`.

## Remote embeddings

`EmbedderClient` posts an `EmbedRequest` to `/embed` with the same JSON fields as before: `texts`, `is_multi` and `max_length`. Both types are in `corio.db.search.embedder`.

Catch `EmbeddingBusyError` from that module when indexing or semantic search is optional. The client raises it only for HTTP 503 with `X-Compute-Error: embedding_busy`. Other HTTP failures propagate normally.

## Search chunk retrieval

`corio.db.search.document.Document.get_chunks` accepts an optional Qdrant `Filter` as `runtime_filter`. Corio ANDs it with the document ID and chunk-index conditions. Use it when several logical collections share one physical Qdrant collection; filtering by the logical collection ID keeps chunk retrieval scoped to the requested collection.


