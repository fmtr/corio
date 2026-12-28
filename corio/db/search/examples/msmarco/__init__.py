"""

Example db.search implementation

"""

from __future__ import annotations

from itertools import chain, islice

import asyncio
import typing
from collections.abc import AsyncIterator
from functools import cached_property

from corio.db.search.builder import Builder
from corio.db.search.client import Client
from corio.db.search.client import models
from corio.db.search.document import Document, Point
from corio.db.search.evaluator import Evaluator
from corio.db.search.query import Query, QueryBasic
from corio.function import ccp
from corio.hash import get_hash_int
from corio.logs import logger

if typing.TYPE_CHECKING:
    from ir_datasets.datasets.msmarco_document import MsMarcoDocument
    from ranx import Qrels


class DocumentMsMarco(Document):
    """

    Selection of documents on general topics, with no specific selection.

    """
    IS_MULTI = False
    title: str
    url: str

    @cached_property
    def text_vector(self) -> str:
        """

        Return the embedding text, prefixing document roots with their title

        """
        if self.is_doc:
            return f'{self.title} {self.text}'
        return self.text

    @ccp
    def Builder(cls) -> type[BuilderMsMarco]:
        """

        Return the builder configured for this document type

        """
        return BuilderMsMarco

    @ccp
    def Evaluator(cls) -> type[EvaluatorMsMarco]:
        """

        Return the evaluator configured for this document type

        """
        return EvaluatorMsMarco


class DatasetMsMarco:
    """

    Shared access to the MS MARCO dataset

    """
    DATASET_NAME = "msmarco-document/trec-dl-2019"

    @cached_property
    def ir_dataset(self) -> typing.Any:
        """

        Load the MS MARCO dataset once for the process

        """
        import ir_datasets
        return ir_datasets.load(self.DATASET_NAME)


class BuilderMsMarco(DatasetMsMarco, Builder):
    """

    Build the MS MARCO search collection, keeping qrels documents present

    """

    TOTAL_DOCS = 50_000

    def get_point(self, data: MsMarcoDocument) -> Point:
        """

        Convert an MS MARCO dataset row into a point

        """

        point = self.Document.Point(
            id=get_hash_int(data.doc_id),
            vector=[]
        )

        document = self.Document(
            id=data.doc_id,
            title=data.title,
            url=data.url,
            text=data.body
        )
        point.document = document
        return point

    async def inserted_ids(self) -> set[str]:
        """

        Scroll the collection for the document identifiers already inserted

        """
        collection = await self.collection()
        ids: set[str] = set()
        offset = None
        while True:
            points, offset = await self.client.scroll(
                collection_name=self.name,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="is_doc",
                            match=models.MatchValue(value=True),
                        )
                    ]
                ),
                with_payload=["id"],
                with_vectors=False,
                limit=10_000,
                offset=offset,
            )
            for point in points:
                ids.add(point.payload["id"])
            if offset is None:
                break
        logger.info(f"Found {len(ids)} already inserted docs")
        return ids

    async def points(self) -> AsyncIterator[Point]:
        """

        Yield points for the remaining target documents, prioritizing qrels docs

        """
        dataset = self.ir_dataset
        inserted_ids = await self.inserted_ids()
        remaining_total = self.TOTAL_DOCS - len(inserted_ids)

        gold_doc_ids = {qrel.doc_id for qrel in dataset.qrels_iter()} - inserted_ids
        gold_doc_ids_count = len(gold_doc_ids)
        gold_doc_ids_session = set(islice(gold_doc_ids, remaining_total))
        remaining_non_gold = remaining_total - len(gold_doc_ids_session)
        logger.info(
            f"Doc targets - {self.TOTAL_DOCS=}, {remaining_total=}, {gold_doc_ids_count=}, {remaining_non_gold=}"
        )

        ids_gold = (dataset.docs.lookup(id) for id in gold_doc_ids_session)
        ids_other = (
            dataset_document
            for dataset_document in islice(
            (
                dataset_document
                for dataset_document in dataset.docs_iter()
                if dataset_document.doc_id not in inserted_ids and dataset_document.doc_id not in gold_doc_ids_session
            ),
            remaining_non_gold,
        )
        )
        data = chain(ids_other, ids_gold)
        for datum in data:
            yield self.get_point(datum)


class EvaluatorMsMarco(DatasetMsMarco, Evaluator):
    """

    Evaluate the MS MARCO collection against its stored qrels

    """

    @cached_property
    def queries(self) -> dict[str, str]:
        """

        Return the dataset queries by identifier

        """
        return {
            query.query_id: query.text
            for query in self.ir_dataset.queries_iter()
        }

    @cached_property
    def qrels(self) -> Qrels:
        """

        Return the dataset qrels as a ranx Qrels object

        """
        from ranx import Qrels
        qrels = Qrels(name=self.name)
        for qrel in self.ir_dataset.qrels_iter():
            qrels.add_score(qrel.query_id, qrel.doc_id, qrel.relevance)
        return qrels


async def build(client: Client) -> None:
    await DocumentMsMarco.build(data=(), client=client)


async def evaluate(client: Client) -> dict[str, dict[str, float]]:
    return await DocumentMsMarco.evaluate(
        query_classes=[Query, QueryBasic],
        client=client,
    )


async def query(client: Client) -> list[Query]:
    texts = ["sql queries in access", "rivers in south america"]
    return [
        query
        async for query in DocumentMsMarco.query(texts=texts, client=client)
    ]


async def main() -> None:
    async with Client() as client:
        await query(client)


if __name__ == "__main__":
    asyncio.run(main())
