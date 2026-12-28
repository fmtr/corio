"""

Async client for the Paperless-ngx REST API.

"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from corio import https

if TYPE_CHECKING:
    from corio.db.search.examples.paperless.document import Paperless, PaperlessIndex


class PaperlessClient:
    """

    Read document metadata and details from a Paperless-ngx instance.

    """

    def __init__(self, base_url: str, token: str, *, instance: str) -> None:
        """

        Configure the Paperless-ngx API connection

        """
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.instance = instance

    @property
    def headers(self) -> dict[str, str]:
        """

        Return the authenticated request headers

        """
        return {"Authorization": f"Token {self.token}"}

    async def _get(self, url: str) -> Any:
        """

        Perform an authenticated GET and return the JSON payload

        """
        async with https.AsyncClient(headers=self.headers) as client:
            response = await client.get(url)
        response.raise_for_status()
        return response.json()

    async def list_documents(self) -> list[PaperlessIndex]:
        """

        Return lightweight Paperless metadata without downloading OCR content.

        """
        from corio.db.search.examples.paperless.document import PaperlessIndex

        url = f"{self.base_url}/api/documents/?truncate_content=true"
        documents = []
        while url:
            page = await self._get(url)
            documents.extend(
                PaperlessIndex.from_paperless(data)
                for data in page["results"]
            )
            url = page["next"]
        return documents

    async def get_document(self, document_id: int) -> Paperless:
        """

        Return a complete Paperless document for indexing.

        """
        from corio.db.search.examples.paperless.document import Paperless

        data = await self._get(f"{self.base_url}/api/documents/{document_id}/")
        return Paperless.from_paperless(data, instance=self.instance)
