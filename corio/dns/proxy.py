from dataclasses import dataclass, field

from corio.dns import client as dns_client
from corio.dns import server
from corio.dns.dm import Exchange
from corio.logs import logger


@dataclass(kw_only=True, eq=False)
class Proxy(server.Plain):
    """

    Base for a DNS Proxy server (plain server) TODO: Allow subclassing of any server type.

    """

    client: dns_client.HTTP = field()

    def process_question(self, exchange: Exchange) -> None:
        """

        Modify exchange based on initial question.

        """
        return

    def process_upstream(self, exchange: Exchange) -> None:
        """

        Modify exchange after upstream response.

        """
        return

    def finalize(self, exchange: Exchange) -> None:
        """

        Finalize a still open exchange.

        """
        exchange.is_complete = True

    async def resolve(self, exchange: Exchange) -> Exchange:
        """

        Resolve a request, processing each stage, initial question, upstream response etc.
        Subclasses can override the relevant processing methods to implement custom behaviour.

        """
        with logger.span(f'Processing question...'):
            self.process_question(exchange)
        if exchange.is_complete:
            return exchange

        with logger.span(f'Making upstream request...'):
            await self.client.resolve(exchange)
        if exchange.is_complete:
            return exchange

        with logger.span(f'Processing upstream response...'):
            self.process_upstream(exchange)
        if exchange.is_complete:
            return exchange

        self.finalize(exchange)

        return exchange
