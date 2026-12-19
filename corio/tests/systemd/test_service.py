from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from corio.systemd import JobError, State, services


@pytest.mark.asyncio
async def test_live_state_reads(monkeypatch):
    unit = Mock()
    monkeypatch.setattr('corio.systemd.service.Unit', lambda name: unit)
    service = services('report', timeout=2)
    unit.Unit.ActiveState = b'activating'
    assert service.state is State.ACTIVATING
    assert not service.active
    unit.Unit.ActiveState = b'failed'
    await service.wait(State.FAILED)
    assert service.failed
    unit.Unit.ActiveState = b'active'
    await service.wait_active()
    assert service.active and not service.failed
    unit.Unit.ActiveState = b'inactive'
    await service.wait_inactive()
    assert service.state is State.INACTIVE


def test_names():
    assert services.report_worker.name == 'report-worker.service'
    assert services('report@a_b.service').name == 'report@a_b.service'


@pytest.mark.asyncio
@pytest.mark.parametrize('outcome', ['done', 'failed', 'canceled'])
@pytest.mark.parametrize('operation', ['start', 'stop', 'restart', 'reload'])
async def test_completion(monkeypatch, operation, outcome):
    bus = Mock()
    bus.get_fd.return_value = 0
    manager = Mock()
    monkeypatch.setattr('corio.systemd.job.DBus', lambda: nullcontext(bus))
    monkeypatch.setattr('corio.systemd.job.Manager', lambda bus: manager)
    submit = getattr(manager.Manager, f'{operation.title()}Unit')
    submit.return_value = b'/job/2'
    unrelated = b'failed' if outcome == 'done' else b'done'
    signals = iter([(1, unrelated), (2, outcome.encode())])

    def process():
        number, result = next(signals)
        message = Mock(body=(number, f'/job/{number}'.encode(), b'report.service', result))
        bus.match_signal.call_args.args[4](message, error=None, userdata=None)
        return message

    bus.process.side_effect = process
    run = getattr(services.report, operation)
    if outcome == 'done':
        await run()
    else:
        with pytest.raises(JobError) as failure:
            await run()
        assert failure.value.result == outcome
    submit.assert_called_once_with(b'report.service', b'replace')
