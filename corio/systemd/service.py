import asyncio
from dataclasses import dataclass
from enum import StrEnum, auto

from contextlib import closing

from sdbus import sd_bus_open_system
from sdbus_async.systemd import Systemd, SystemdUnit
from sdbus_block.systemd import Systemd as BlockingSystemd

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
        with closing(sd_bus_open_system()) as bus:
            path = BlockingSystemd(bus).load_unit(self.name)
            request = bus.new_property_get_message(
                'org.freedesktop.systemd1', path, 'org.freedesktop.systemd1.Unit', 'ActiveState',
            )
            _, value = bus.call(request).get_contents()
            return State(value)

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
            with closing(sd_bus_open_system()) as bus:
                path = await Systemd(bus).load_unit(self.name)
                unit = SystemdUnit(path, bus)
                while await unit.active_state != state:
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
