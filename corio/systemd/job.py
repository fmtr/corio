from __future__ import annotations

import asyncio
import select
from enum import StrEnum
from threading import Event

from pystemd.dbuslib import DBus, DbusMessage
from pystemd.systemd1 import Manager


class Action(StrEnum):
    START = 'StartUnit'
    STOP = 'StopUnit'
    RESTART = 'RestartUnit'
    RELOAD = 'ReloadUnit'


class JobError(RuntimeError):
    def __init__(self, job: Job, result: str):
        self.job = job
        self.result = result
        super().__init__(f'{job.action} {job.unit}: {result}')


class Job:
    def __init__(self, unit: str, action: Action):
        self.unit = unit
        self.action = action
        self.results: dict[bytes, bytes] = {}
        self.cancelled = Event()

    def removed(self, message: DbusMessage, **kwargs):
        message.process_reply(False)
        _, path, _, result = message.body
        self.results[path] = result

    def submit(self, bus: DBus) -> bytes:
        manager = Manager(bus=bus)
        manager.load()
        bus.match_signal(
            manager.destination, manager.path, b'org.freedesktop.systemd1.Manager',
            b'JobRemoved', self.removed, None,
        )
        manager.Manager.Subscribe()
        submit = getattr(manager.Manager, self.action.value)
        return submit(self.unit.encode(), b'replace')

    async def run(self):
        try:
            await asyncio.to_thread(self.execute)
        finally:
            self.cancelled.set()

    def execute(self):
        with DBus() as bus:
            path = self.submit(bus)
            # pystemd's DBus.wait holds the GIL, starving the asyncio loop.
            poller = select.poll()
            poller.register(bus.get_fd(), select.POLLIN)
            while path not in self.results:
                if self.cancelled.is_set():
                    return
                if bus.process().is_empty() and path not in self.results:
                    poller.poll(250)
            result = self.results[path].decode()
            if result != 'done':
                raise JobError(self, result)
