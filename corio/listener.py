from contextlib import suppress
from ipaddress import ip_address


class ListenerMixin:
    host: str
    port: int

    @property
    def bind_address(self) -> str:
        if ':' in self.host:
            return f'[{self.host}]:{self.port}'
        return f'{self.host}:{self.port}'

    @property
    def is_loopback(self) -> bool:
        # Hostnames are valid bind targets. Don't perform DNS lookups for logging.
        with suppress(ValueError):
            return ip_address(self.host).is_loopback
        return self.host.lower().removesuffix('.') == 'localhost'

    @property
    def loopback_note(self) -> str:
        return ' (this machine only)' if self.is_loopback else ''
