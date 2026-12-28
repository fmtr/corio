import asyncio
from dataclasses import dataclass
from enum import StrEnum, auto

from contextlib import closing

from sdbus import sd_bus_open_system
from sdbus_async.systemd import Systemd, SystemdUnit
from sdbus_block.systemd import Systemd as BlockingSystemd

from corio.systemd.job import Action, Job


class State(StrEnum):
    """

    Active states of a systemd unit.

    """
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
    """

    Handle for controlling and observing a systemd service unit.

    """
    name: str
    timeout: float = 300

    @property
    def state(self) -> State:
        """

        Return the unit's current active state

        """
        with closing(sd_bus_open_system()) as bus:
            path = BlockingSystemd(bus).load_unit(self.name)
            request = bus.new_property_get_message(
                'org.freedesktop.systemd1', path, 'org.freedesktop.systemd1.Unit', 'ActiveState',
            )
            _, value = bus.call(request).get_contents()
            return State(value)

    @property
    def active(self) -> bool:
        """

        Return whether the unit is active

        """
        return self.state is State.ACTIVE

    @property
    def failed(self) -> bool:
        """

        Return whether the unit is in a failed state

        """
        return self.state is State.FAILED

    async def _run(self, action: Action) -> None:
        """

        Run a unit action through a systemd job with the unit timeout

        """
        async with asyncio.timeout(self.timeout):
            await Job(self.name, action).run()

    async def start(self) -> None:
        """

        Start the unit

        """
        await self._run(Action.START)

    async def stop(self) -> None:
        """

        Stop the unit

        """
        await self._run(Action.STOP)

    async def restart(self) -> None:
        """

        Restart the unit

        """
        await self._run(Action.RESTART)

    async def reload(self) -> None:
        """

        Reload the unit

        """
        await self._run(Action.RELOAD)

    async def wait(self, state: State) -> None:
        """

        Wait until the unit reaches the given state

        """
        async with asyncio.timeout(self.timeout):
            with closing(sd_bus_open_system()) as bus:
                path = await Systemd(bus).load_unit(self.name)
                unit = SystemdUnit(path, bus)
                while await unit.active_state != state:
                    await asyncio.sleep(0.25)

    async def wait_active(self) -> None:
        """

        Wait until the unit is active

        """
        await self.wait(State.ACTIVE)

    async def wait_inactive(self) -> None:
        """

        Wait until the unit is inactive

        """
        await self.wait(State.INACTIVE)


class Services:
    """

    Factory that resolves names to service handles.

    """
    SUFFIX = '.service'

    def __call__(self, name: str, timeout: float = Service.timeout) -> Service:
        """

        Return a service handle, appending the unit suffix when missing

        """
        if not name.endswith(self.SUFFIX):
            name += self.SUFFIX
        return Service(name, timeout)

    def __getattr__(self, name: str) -> Service:
        return self(name.replace('_', '-'))


services = Services()
