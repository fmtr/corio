import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from corio.systemd import JobError, State, services


def test_names():
    assert services.report_worker.name == 'report-worker.service'
    assert services('report@a_b.service').name == 'report@a_b.service'


@pytest.mark.asyncio
async def test_state_reads(monkeypatch):
    bus = Mock()
    monkeypatch.setattr('corio.systemd.service.sd_bus_open_system', lambda: bus)
    monkeypatch.setattr('corio.systemd.service.BlockingSystemd', Mock())
    service = services.report
    bus.call.return_value.get_contents.side_effect = [('s', state) for state in ('activating', 'failed', 'active')]
    assert service.state is State.ACTIVATING
    assert service.failed
    assert service.active
    assert bus.close.call_count == 3


@pytest.mark.asyncio
async def test_wait(monkeypatch):
    bus = Mock()
    manager = AsyncMock()
    unit = Mock()
    unit.active_state = asyncio.sleep(0, result='active')
    monkeypatch.setattr('corio.systemd.service.sd_bus_open_system', lambda: bus)
    monkeypatch.setattr('corio.systemd.service.Systemd', lambda bus: manager)
    monkeypatch.setattr('corio.systemd.service.SystemdUnit', lambda path, bus: unit)
    await services.report.wait_active()
    manager.load_unit.assert_awaited_once_with('report.service')
    bus.close.assert_called_once()


@pytest.fixture
def connection(monkeypatch):
    bus = Mock(match_signal_async=AsyncMock(return_value=Mock()))
    manager = AsyncMock()
    monkeypatch.setattr('corio.systemd.job.sd_bus_open_system', lambda: bus)
    monkeypatch.setattr('corio.systemd.job.Systemd', lambda bus: manager)
    return bus, manager


@pytest.mark.asyncio
@pytest.mark.parametrize('outcome', ['done', 'failed', 'canceled'])
@pytest.mark.parametrize('operation', ['start', 'stop', 'restart', 'reload'])
async def test_completion(connection, operation, outcome):
    bus, manager = connection

    def submit(name, mode):
        manager.subscribe.assert_awaited_once()
        callback = bus.match_signal_async.await_args.args[-1]
        unrelated = 'failed' if outcome == 'done' else 'done'
        for number, result in enumerate([unrelated, outcome], 1):
            message = Mock()
            message.get_contents.return_value = number, f'/job/{number}', name, result
            callback(message)
        return '/job/2'

    method = getattr(manager, f'{operation}_unit')
    method.side_effect = submit
    run = getattr(services('report', timeout=1), operation)
    if outcome == 'done':
        await run()
    else:
        with pytest.raises(JobError) as failure:
            await run()
        assert failure.value.result == outcome
    method.assert_awaited_once_with('report.service', 'replace')
    bus.match_signal_async.return_value.close.assert_called_once()
    bus.close.assert_called_once()


@pytest.mark.asyncio
async def test_timeout(connection):
    bus, manager = connection
    with pytest.raises(TimeoutError):
        await services('report', timeout=0.05).start()
    manager.start_unit.assert_awaited_once()
    bus.match_signal_async.return_value.close.assert_called_once()
    bus.close.assert_called_once()
