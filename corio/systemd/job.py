from __future__ import annotations

import asyncio
from contextlib import closing
from enum import StrEnum

from sdbus import sd_bus_open_system
from sdbus.sd_bus_internals import SdBusMessage
from sdbus_async.systemd import Systemd


class Action(StrEnum):
    START = 'start_unit'
    STOP = 'stop_unit'
    RESTART = 'restart_unit'
    RELOAD = 'reload_unit'


class JobError(RuntimeError):
    def __init__(self, job: Job, result: str):
        self.job = job
        self.result = result
        super().__init__(f'{job.action} {job.unit}: {result}')


class Job:
    def __init__(self, unit: str, action: Action):
        self.unit = unit
        self.action = action
        self.results: asyncio.Queue[tuple[str, str]] = asyncio.Queue()

    def removed(self, message: SdBusMessage):
        _, path, _, result = message.get_contents()
        self.results.put_nowait((path, result))

    async def run(self):
        with closing(sd_bus_open_system()) as bus:
            manager = Systemd(bus)
            # Install the match before submitting even a very short oneshot.
            slot = await bus.match_signal_async(
                'org.freedesktop.systemd1', '/org/freedesktop/systemd1',
                'org.freedesktop.systemd1.Manager', 'JobRemoved', self.removed,
            )
            with closing(slot):
                await manager.subscribe()
                submit = getattr(manager, self.action.value)
                path = await submit(self.unit, 'replace')
                await self.wait(path)

    async def wait(self, path: str):
        while True:
            removed, result = await self.results.get()
            if removed != path:
                continue
            if result != 'done':
                raise JobError(self, result)
            return
