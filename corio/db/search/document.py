"""

Document and point models for `corio.db.search`.

"""
from __future__ import annotations

from collections.abc import AsyncIterator, Iterable, Iterator
from datetime import datetime
from functools import cached_property
from pydantic import Field
from pydantic.json_schema import SkipJsonSchema
from qdrant_client.http import models
from qdrant_client.http.models import PointStruct
from types import UnionType
from typing import Annotated, Any, TYPE_CHECKING, ClassVar, Union, get_args, get_origin
from uuid import UUID

from corio import dm
from corio.db.search.client import Client
from corio.db.search.constants import TOKENS_WORDS_FACTOR
from corio.db.search.embedder import EmbedderClient, Vectors
from corio.db.search.query import Query
from corio.function import ccp
from corio.hash import get_hash_int
from corio.strings import chunk_sliding, get_docstring

if TYPE_CHECKING:
    from corio.db.search.builder import Builder
    from corio.db.search.evaluator import Evaluator


class Index:
    """

    Mark a document field for a Qdrant payload index.

    """


class Document(dm.Base):
    """

    Base document stored with each search point and root of a collection definition.

    """

    id: Annotated[str, Index()] = Field()
    text: str
    is_doc: Annotated[bool, Index()] = Field(default=True)
    chunk_idx: Annotated[int | None, Index()] = Field(default=None)
    score: SkipJsonSchema[float | None] = Field(default=None, exclude=True)

    MAX_LENGTH: ClassVar[int] = 256
    IS_MULTI: ClassVar[bool] = True
    INDEX_TYPES: ClassVar[dict[type, models.PayloadSchemaType]] = {
        str: models.PayloadSchemaType.KEYWORD,
        list[str]: models.PayloadSchemaType.KEYWORD,
        int: models.PayloadSchemaType.INTEGER,
        float: models.PayloadSchemaType.FLOAT,
        bool: models.PayloadSchemaType.BOOL,
        datetime: models.PayloadSchemaType.DATETIME,
        UUID: models.PayloadSchemaType.UUID,
    }

    @ccp
    def name(cls) -> str:
        """

        Return the document type name

        """
        return cls.__name__

    @ccp
    def description(cls) -> str:
        """

        Return the document type docstring as its description

        """
        return get_docstring(cls)

    @classmethod
    def field_type(cls, annotation: type) -> type:
        """

        Return the concrete type used for a field index.

        """
        origin = get_origin(annotation)
        if origin not in (UnionType, Union):
            return annotation

        return next(
            argument
            for argument in get_args(annotation)
            if argument is not type(None)
        )

    @ccp
    def indexes(cls) -> list[dict[str, Any]]:
        """

        Return the Qdrant payload indexes declared by the document fields.

        """
        return [
            dict(
                field_name=name,
                field_schema=cls.INDEX_TYPES[cls.field_type(field.annotation)],
            )
            for name, field in cls.model_fields.items()
            if any(isinstance(metadata, Index) for metadata in field.metadata)
        ]

    @ccp
    def Point(cls) -> type[Point]:
        """

        Return the internal point type bound to this document.

        """
        point = type(
            f"{cls.__name__}{Point.__name__}",
            (Point,),
            {"__module__": cls.__module__, Document.__name__: cls},
        )
        return point

    @ccp
    def Builder(cls) -> type[Builder]:
        """

        Return the builder configured for this document.

        """
        from corio.db.search.builder import Builder
        return Builder

    @ccp
    def Evaluator(cls) -> type[Evaluator]:
        """

        Return the evaluator configured for this document.

        """
        from corio.db.search.evaluator import Evaluator
        return Evaluator

    @ccp
    def Query(cls) -> type[Query]:
        """

        Return the query type bound to this document

        """
        return Query

    @cached_property
    def text_vector(self) -> str:
        """

        Return the text used for embedding

        """
        return self.text

    @ccp
    def embedder(cls) -> EmbedderClient:
        return EmbedderClient(is_multi=cls.IS_MULTI, max_length=cls.MAX_LENGTH)

    @classmethod
    async def build(
            cls,
            data: Iterable[Any] | None = None,
            *,
            client: Client,
    ) -> None:
        """

        Build the collection for this document type from the given data

        """
        builder = cls.Builder(document_type=cls, client=client, data=data)
        await builder.build()

    @classmethod
    def query(
        cls,
        texts: list[str],
            client: Client,
        *,
        runtime_filter: models.Filter | None = None,
    ) -> AsyncIterator[Query]:
        """

        Return an async iterator of queries for the given texts

        """
        from corio.db.search.querier import Querier

        querier = Querier(document_type=cls, client=client)
        return querier.query(texts, runtime_filter=runtime_filter)

    @classmethod
    async def get(cls, client: Client, id: str) -> Document:
        """

        Fetch a single document by its identifier

        """
        points = await client.retrieve(
            collection_name=cls.name,
            ids=[get_hash_int(id)],
            with_payload=True,
            with_vectors=False,
        )
        point = next(iter(points))
        return cls.model_validate(point.payload)

    @classmethod
    async def get_chunks(
        cls,
        client: Client,
        id: str,
        chunks: list[int],
        *,
        runtime_filter: models.Filter | None = None,
    ) -> list[Document]:
        """

        Fetch specific chunks of a document by its identifier

        """
        conditions = [
            models.FieldCondition(
                key="id",
                match=models.MatchValue(value=id),
            ),
            models.FieldCondition(
                key="chunk_idx",
                match=models.MatchAny(any=chunks),
            ),
        ]
        if runtime_filter is not None:
            conditions.append(runtime_filter)

        points, _ = await client.scroll(
            collection_name=cls.name,
            scroll_filter=models.Filter(must=conditions),
            with_payload=True,
            with_vectors=False,
            limit=len(chunks),
        )
        return [cls.model_validate(point.payload) for point in points]

    @classmethod
    async def evaluate(
            cls,
            query_classes: list[type[Query]] | None = None,
            *,
            limit: int = 100,
            metrics: list[str] | None = None,
            client: Client,
    ) -> dict[str, dict[str, float]]:
        """

        Evaluate query classes against this document type's collection

        """
        evaluator = cls.Evaluator(document_type=cls, client=client)
        return await evaluator.evaluate(
            query_classes=query_classes,
            limit=limit,
            metrics=metrics,
        )


class Point(PointStruct):
    """

    Internal Qdrant point model bound to a document type.

    """

    Document: ClassVar[type[Document]] = Document
    STRIDE_FACTOR: ClassVar[float] = 0.25

    @property
    def document(self) -> Document:
        return self.Document.model_validate(self.payload)

    @document.setter
    def document(self, value: Document) -> None:
        self.payload = value.model_dump()

    @property
    def vectors(self) -> Vectors:
        return Vectors.model_validate(self.vector)

    @vectors.setter
    def vectors(self, value: Vectors) -> None:
        """

        Set the vector mapping without recursively serializing nested Qdrant models.

        """
        self.vector = dict(value)

    @property
    def text_vector(self) -> str:
        return self.document.text_vector

    def chunk(self, text: str) -> list[str]:
        """

        Split text into sliding-window chunks sized from the document configuration

        """
        window = int(self.Document.MAX_LENGTH * TOKENS_WORDS_FACTOR)
        stride = int(window * self.STRIDE_FACTOR)
        return chunk_sliding(text, window, stride)

    @property
    def points(self) -> Iterator[Point]:
        """

        Yield this point plus chunked child points derived from its document

        """
        yield self

        document = self.document
        chunks = self.chunk(document.text) or [document.text]
        for i, subtext in enumerate(chunks):
            document = self.document
            document.text = subtext
            document.chunk_idx = i
            document.is_doc = False
            point_id = get_hash_int(f"{document.id}/{i}")
            chunk = self.__class__(id=point_id, vector=[])
            chunk.document = document
            yield chunk
