"""

Query shapes for `corio.db.search`.

"""

from __future__ import annotations

from functools import cached_property
from qdrant_client.http import models
from qdrant_client.http.models import Filter
from typing import TYPE_CHECKING, Generic, TypeVar

from corio.db.search.constants import DENSE, MULTI, SIMPLE, SPARSE
from corio.inherit import Inherit

if TYPE_CHECKING:
    from corio.db.search.embedder import Vectors

type QueryPayload = dict[
    str, str | int | list[float] | list[list[float]] | models.SparseVector | models.FusionQuery
    | models.Prefetch | list[models.Prefetch] | Filter
]

DocumentT = TypeVar("DocumentT")
EmbedderT = TypeVar("EmbedderT")


class Query(Generic[DocumentT, EmbedderT]):
    """

    Base qdrant query shape for the search stack.

    """

    DESCRIPTION = "rrf_sparse_dense_bm25_then_multi"

    def __init__(
        self,
        text: str,
        *,
        limit: int,
        is_multi: bool = True,
        runtime_filter: Filter | None = None,
    ):
        """

        Initialize the query with its text and search parameters

        """
        self.text = text
        self.embedding = None
        self.limit = limit
        self.is_multi = is_multi
        self.runtime_filter = runtime_filter
        self.hits = []

    @property
    def text_vector(self) -> str:
        """

        Return the text used for embedding

        """
        return self.text

    @property
    def vectors(self) -> Vectors:
        """

        Return the embedding vectors attached to this query

        """
        return self.embedding

    @vectors.setter
    def vectors(self, value: Vectors) -> None:
        self.embedding = value

    @cached_property
    def sparse(self) -> QueryPayload:
        """

        Return the sparse vector query payload

        """
        return Sparse(self).data

    @cached_property
    def dense(self) -> QueryPayload:
        """

        Return the dense vector query payload

        """
        return Dense(self).data

    @cached_property
    def simple(self) -> QueryPayload:
        """

        Return the BM25 query payload

        """
        return Simple(self).data

    @cached_property
    def fusion(self) -> QueryPayload:
        """

        Return the multi-source fusion query payload

        """
        return Fusion(self).data

    @cached_property
    def multi(self) -> QueryPayload:
        """

        Return the ColBERT multi-vector query payload

        """
        return Multi(self).data

    @cached_property
    def data(self) -> QueryPayload:
        """

        Return the query payload, with multi-vector reranking when enabled

        """
        if self.is_multi:
            data = dict(prefetch=models.Prefetch(**self.fusion), **self.multi)
        else:
            data = self.fusion
        return data

    @cached_property
    def filter(self) -> dict[str, Filter]:
        """

        Return the payload filter restricting results to chunk points

        """
        conditions = [
            models.FieldCondition(
                key="is_doc",
                match=models.MatchValue(value=False),
            )
        ]
        if self.runtime_filter:
            conditions.append(self.runtime_filter)

        return dict(filter=Filter(must=conditions))

    @cached_property
    def query(self) -> QueryPayload:
        """

        Combine the filter, payload, and request options

        """
        return self.filter | self.data | self.root

    @cached_property
    def root(self) -> dict[str, int]:
        """

        Return the base request options

        """
        return dict(with_payload=True, limit=self.limit)

    @cached_property
    def request(self) -> models.QueryRequest:
        """

        Return the assembled Qdrant query request

        """
        return models.QueryRequest(**self.query)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({repr(self.text)})"


class QueryBasic(Query[DocumentT, EmbedderT]):
    """

    Query shape that skips multi-vector reranking.

    """

    DESCRIPTION = "simple"

    @cached_property
    def data(self) -> QueryPayload:
        """

        Return the BM25 payload directly, skipping fusion and reranking

        """
        return self.simple


class QueryIndex(Inherit[Query[DocumentT, EmbedderT]], Generic[DocumentT, EmbedderT]):
    """

    Shared base for cached query variants.

    """


class Sparse(QueryIndex[DocumentT, EmbedderT]):
    """

    Sparse vector query payload.

    """

    @cached_property
    def data(self) -> QueryPayload:
        """

        Return the sparse vector query payload

        """
        return dict(
            query=self.embedding.sparse,
            using=SPARSE,
            limit=self.limit * 10,
        )


class Dense(QueryIndex[DocumentT, EmbedderT]):
    """

    Dense vector query payload.

    """

    @cached_property
    def data(self) -> QueryPayload:
        """

        Return the dense vector query payload

        """
        return dict(
            query=self.embedding.dense,
            using=DENSE,
            limit=self.limit * 10,
        )


class Simple(QueryIndex[DocumentT, EmbedderT]):
    """

    BM25 query payload.

    """

    @cached_property
    def data(self) -> QueryPayload:
        """

        Return the BM25 query payload

        """
        return dict(
            query=self.embedding.simple,
            using=SIMPLE,
            limit=self.limit * 10,
        )


class Fusion(QueryIndex[DocumentT, EmbedderT]):
    """

    Multi-source fusion query payload.

    """

    @cached_property
    def data(self) -> QueryPayload:
        """

        Return the fused prefetch query payload

        """
        return dict(
            prefetch=[
                models.Prefetch(**self.sparse, **self.filter),
                models.Prefetch(**self.dense, **self.filter),
                models.Prefetch(**self.simple, **self.filter),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=self.limit * 5,
        )


class Multi(QueryIndex[DocumentT, EmbedderT]):
    """

    ColBERT multi-vector query payload.

    """

    @cached_property
    def data(self) -> QueryPayload:
        """

        Return the ColBERT multi-vector query payload

        """
        return dict(
            query=self.embedding.multi,
            using=MULTI,
        )
