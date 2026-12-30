import beanie
from beanie.odm import actions
from functools import cached_property
from pymongo import AsyncMongoClient
from typing import Any, List

from corio import dm
from corio.logs import logger

ModifyEvents = [
    actions.Insert,
    actions.Replace,
    actions.Save,
    actions.SaveChanges,
    actions.Update
]

PORT = 27017
HOST='document.db.gex.fmtr.dev'

class Document(beanie.Document, dm.Base):
    """

    Document stub.

    """


class Client:
    """

    MongoDB document-database client.

    """

    def __init__(
            self,
            name: str,
            host: str = HOST,
            port: int = PORT,
            documents: List[beanie.Document] | None = None,
            is_tls: bool = True,
            username: str | None = None,
            password: str | None = None,
            auth_source: str | None = None,
    ):
        """

        Configure the client and connect lazily to the database

        """
        self.name = name
        self.host = host
        self.port = port
        self.documents = documents
        self.is_tls = is_tls

        options: dict[str, Any] = dict(self.client_options)
        if username is not None or password is not None:
            # Pin the mechanism so the driver rejects half-supplied credentials.
            options.update(username=username, password=password, authmechanism='DEFAULT')
        if auth_source is not None:
            options['authSource'] = auth_source

        self.client = AsyncMongoClient(self.uri, **options)
        self.db = self.client[self.name]

    @cached_property
    def client_options(self) -> dict[str, bool]:
        """

        Return the Mongo client connection options

        """
        return dict(
            tz_aware=True,
            tls=self.is_tls,
        )

    @cached_property
    def uri(self) -> str:
        """

        Return the Mongo connection URI

        """
        return f'mongodb://{self.host}:{self.port}'

    async def connect(self) -> Any:
        """

        Initialize Beanie against the configured database

        """
        with logger.span(f'Connecting to document database {self.uri=} {self.name=}'):
            return await beanie.init_beanie(database=self.db, document_models=self.documents)
