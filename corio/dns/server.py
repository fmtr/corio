from __future__ import annotations

import asyncio
import socket
import struct
from collections.abc import Coroutine
from dataclasses import dataclass, field
from datetime import timedelta
from functools import cached_property
from typing import TYPE_CHECKING

from dns import rcode as dnspython_rcode
from logfire import LogfireSpan

from corio import caching as caching
from corio.dns.dm import Exchange, Response
from corio.listener import ListenerMixin
from corio.logs import logger

if TYPE_CHECKING:
    from corio.dns import client as dns_client


@dataclass(kw_only=True, eq=False)
class Plain(ListenerMixin, asyncio.DatagramProtocol):
    """

    Async base class for a plain DNS server using asyncio DatagramProtocol.

    """

    host: str
    port: int
    transport: asyncio.DatagramTransport | None = field(default=None, init=False)
    wildcard_socket: socket.socket | None = field(default=None, init=False)
    # Linux struct in_pktinfo: interface index, local address, packet destination.
    PKTINFO = struct.Struct('=I4s4s')
    background_tasks: set[asyncio.Task[None]] = field(default_factory=set, init=False)
    client_name_lookups: dict[str, asyncio.Task[None]] = field(default_factory=dict, init=False)
    started: asyncio.Event = field(default_factory=asyncio.Event, init=False)
    client: dns_client.Plain | dns_client.HTTP | None = field(default=None, init=False)

    @cached_property
    def loop(self) -> asyncio.AbstractEventLoop:
        """

        Return the event loop used by the server.

        """
        return asyncio.get_event_loop()

    @cached_property
    def cache(self) -> caching.TLRU:
        """

        Overridable cache.

        """
        cache = caching.TLRU(maxsize=1_024, ttu_static=timedelta(hours=1), desc='DNS Request')
        return cache

    @cached_property
    def client_names(self) -> caching.TLRU:
        """

        Cache client IP to reverse-DNS name, including negative results.

        """
        return caching.TLRU(maxsize=256, ttu_static=timedelta(hours=1), desc='DNS Client Name')

    TITLE = 'DNS server'

    @property
    def message(self) -> str:
        """

        Return a human-readable listening address.

        """
        return f'{self.TITLE} listening on {self.bind_address}{self.loopback_note}'

    def connection_made(self, transport: asyncio.DatagramTransport) -> None:
        """

        Record the transport and mark the server as started.

        """
        self.transport = transport
        self.started.set()
        logger.info(self.message)

    async def wait_started(self) -> None:
        """

        Wait until the server is listening.

        """
        await self.started.wait()

    def datagram_received(self, data: bytes, addr: tuple[str, int], local_ip: bytes | None = None) -> None:
        """

        Parse a received datagram and schedule its exchange.

        """
        ip, port = addr
        exchange = Exchange.from_wire(data, ip=ip, port=port)
        self.create_background_task(self.handle(exchange, local_ip))

    def create_background_task(self, coroutine: Coroutine[None, None, None]) -> asyncio.Task[None]:
        """

        Create and track an asyncio task until completion.

        """
        task = asyncio.create_task(coroutine)
        self.background_tasks.add(task)
        task.add_done_callback(self._background_task_done)
        return task

    def _background_task_done(self, task: asyncio.Task[None]) -> None:
        """

        Remove a completed task and log any exception.

        """
        self.background_tasks.discard(task)
        if task.cancelled():
            return
        if exception := task.exception():
            logger.exception(str(exception))

    async def wait_for_background_tasks(self) -> None:
        """

        Wait for currently scheduled background work, primarily for shutdown and tests.

        """
        while self.background_tasks:
            await asyncio.gather(*tuple(self.background_tasks))

    async def start(self) -> None:
        """

        Start the async UDP server.

        """
        try:
            if self.host == '0.0.0.0':
                self.start_wildcard_socket()
            else:
                await self.loop.create_datagram_endpoint(lambda: self, local_addr=(self.host, self.port))
            await asyncio.Future()  # Run until cancelled.
        finally:
            await self.close()

    def start_wildcard_socket(self) -> None:
        """

        Bind a wildcard UDP socket that preserves local destination addresses.

        """
        sock = self.wildcard_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_PKTINFO, 1)
        sock.setblocking(False)
        sock.bind((self.host, self.port))
        self.loop.add_reader(sock, self.receive_wildcard)
        self.started.set()
        logger.info(self.message)

    def receive_wildcard(self) -> None:
        """

        Read a wildcard datagram and its local destination.

        """
        data, ancillary, _, addr = self.wildcard_socket.recvmsg(65535, socket.CMSG_SPACE(self.PKTINFO.size))
        pktinfo = next(value for level, kind, value in ancillary if (level, kind) == (socket.IPPROTO_IP, socket.IP_PKTINFO))
        _, local_ip, _ = self.PKTINFO.unpack(pktinfo)
        self.datagram_received(data, addr, local_ip)

    async def close(self) -> None:
        """

        Stop accepting datagrams and release outstanding async resources.

        """
        if self.wildcard_socket is not None:
            self.loop.remove_reader(self.wildcard_socket)
            self.wildcard_socket.close()
            self.wildcard_socket = None
        if self.transport is not None:
            self.transport.close()
            self.transport = None
        self.started.clear()

        tasks = tuple(self.background_tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        if self.client is not None:
            await self.client.aclose()

    async def resolve(self, exchange: Exchange) -> Exchange:
        """

        To be defined in subclasses.

        """
        raise NotImplementedError

    def check_cache(self, exchange: Exchange) -> None:
        """

        Apply a cached response to the exchange if present.

        """
        if exchange.key in self.cache:
            logger.info(f'Request found in cache.')
            exchange.response = self.cache[exchange.key]
            exchange.response.message.id = exchange.request.message.id
            exchange.is_complete = True

    def get_span(self, exchange: Exchange) -> LogfireSpan:
        """

        Get handling span.

        """
        request = exchange.request
        span = logger.span(
            f'Handling request {exchange.client_name=} {request.message.id=} {request.type_text} {request.name_text} {request.question=}...'
        )
        return span

    def log_response(self, exchange: Exchange) -> None:
        """

        Log the completed response.

        """
        request = exchange.request
        response = exchange.response
        logger.info(
            f'Resolution complete {exchange.client_name=} {request.message.id=} {request.type_text} {request.name_text} {request.question=} {exchange.is_complete=} {response.rcode=} {response.rcode_text=} {response.answer=} {response.blocked_by=}...'
        )

    def log_dns_errors(self, exchange: Exchange) -> None:
        """

        Warn about any errors.

        """
        if exchange.response.rcode != dnspython_rcode.NOERROR:
            logger.warning(f'Error {exchange.response.rcode_text=}')

    async def handle(self, exchange: Exchange, local_ip: bytes | None = None) -> None:
        """

        Handle a received exchange through cache, resolution, reply, and client-name lookup.

        """
        if not exchange.request.is_valid:
            raise ValueError(f'Only one question per request is supported. Got {len(exchange.request.question)} questions.')

        client_name_is_cached = exchange.ip in self.client_names
        if not exchange.is_internal and client_name_is_cached:
            exchange.client_name = self.client_names[exchange.ip]

        with self.get_span(exchange):
            with logger.span(f'Checking cache...'):
                self.check_cache(exchange)

            if not exchange.is_complete:
                try:
                    exchange = await self.resolve(exchange)
                except Exception as exception:
                    response = exchange.request.get_response_template()
                    response.set_rcode(dnspython_rcode.SERVFAIL)
                    exchange.response = Response.from_message(response)
                    exchange.is_complete = True
                    logger.exception(str(exception))
                else:
                    self.cache[exchange.key] = exchange.response

            self.log_dns_errors(exchange)
            self.log_response(exchange)

            if not exchange.is_internal:
                self.send_reply(exchange, local_ip)
                if not client_name_is_cached:
                    self.start_client_name_lookup(exchange)

    def send_reply(self, exchange: Exchange, local_ip: bytes | None) -> None:
        """

        Send the response to the client, preserving the local address when available.

        """
        wire = exchange.response.message.to_wire()
        if local_ip is None:
            self.transport.sendto(wire, exchange.addr)
            return

        # Set the source address, leaving interface selection to normal routing.
        pktinfo = self.PKTINFO.pack(0, local_ip, bytes(4))
        ancillary = [(socket.IPPROTO_IP, socket.IP_PKTINFO, pktinfo)]
        self.wildcard_socket.sendmsg([wire], ancillary, 0, exchange.addr)

    def start_client_name_lookup(self, exchange: Exchange) -> None:
        """

        Start a reverse client-name lookup unless one is already running.

        """
        if exchange.ip in self.client_name_lookups:
            return
        task = self.create_background_task(self.resolve_client_name(exchange))
        self.client_name_lookups[exchange.ip] = task

    async def resolve_client_name(self, exchange: Exchange) -> None:
        """

        Resolve and cache the client's reverse-DNS name.

        """
        try:
            reverse = exchange.reverse
            await self.handle(reverse)
            client_name = None
            if reverse.response.answer:
                client_name = reverse.question_last.name.to_text()
            else:
                logger.warning(f'Client name could not be resolved {exchange.ip=}.')
            self.client_names[exchange.ip] = client_name
        except Exception as exception:
            self.client_names[exchange.ip] = None
            logger.exception(str(exception))
        finally:
            self.client_name_lookups.pop(exchange.ip, None)
