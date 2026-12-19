import asyncio
from dataclasses import dataclass
from enum import StrEnum, auto

from pystemd.systemd1 import Unit

from corio.systemd.job import Action, Job


class State(StrEnum):
    ACTIVE = auto()
    RELOADING = auto()
    INACTIVE = auto()
    FAILED = auto()
    ACTIVATING = auto()
    DEACTIVATING = auto()
    MAINTENANCE = auto()
    REFRESHING = auto()


@dataclass(frozen=True)
class Service:
    name: str
    timeout: float = 300

    @property
    def state(self) -> State:
        unit = Unit(self.name.encode())
        unit.load()
        return State(unit.Unit.ActiveState.decode())

    @property
    def active(self) -> bool:
        return self.state is State.ACTIVE

    @property
    def failed(self) -> bool:
        return self.state is State.FAILED

    async def _run(self, action: Action):
        async with asyncio.timeout(self.timeout):
            await Job(self.name, action).run()

    async def start(self):
        await self._run(Action.START)

    async def stop(self):
        await self._run(Action.STOP)

    async def restart(self):
        await self._run(Action.RESTART)

    async def reload(self):
        await self._run(Action.RELOAD)

    async def wait(self, state: State):
        async with asyncio.timeout(self.timeout):
            while await asyncio.to_thread(lambda: self.state) != state:
                await asyncio.sleep(0.25)

    async def wait_active(self):
        await self.wait(State.ACTIVE)

    async def wait_inactive(self):
        await self.wait(State.INACTIVE)


class Services:
    SUFFIX = '.service'

    def __call__(self, name: str, timeout: float = Service.timeout) -> Service:
        if not name.endswith(self.SUFFIX):
            name += self.SUFFIX
        return Service(name, timeout)

    def __getattr__(self, name: str) -> Service:
        return self(name.replace('_', '-'))


services = Services()
