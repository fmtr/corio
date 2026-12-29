---
weight: 530
---

# Manage system services

Install `corio[systemd]` on Linux. On platforms covered by the `sdbus` binary wheels, no compiler or libsystemd development headers are needed. Operations use the system bus and the caller's systemd permissions.

Import `services` from `corio.systemd`. Attribute access maps underscores to hyphens: `services.report_worker` represents `report-worker.service`. Use `services('report@east_1', timeout=20)` for literal names, instances, or a custom timeout in seconds. The `.service` suffix is optional here.

## Wait for a job

Await `start()`, `stop()`, `restart()` or `reload()` on a service. Each call waits for its own systemd job, not just a change in unit state. A successful oneshot can already be inactive when `start()` returns. Application readiness is separate.

`JobError.result` gives the unsuccessful job result. D-Bus errors such as missing units or denied access propagate directly.

## Observe state

Import `State` from `corio.systemd`. `service.state` returns the systemd `ActiveState` as a `State` member, e.g. `State.ACTIVATING`, not the service-specific `SubState`. Each access to `state`, `active` or `failed` performs a synchronous read. Use `await service.wait(State.ACTIVE)` to wait for a specific state. Use `await service.wait_active()` or `await service.wait_inactive()` to wait for a state without submitting a job.

!!! warning "Timeout and cancellation"
    The default timeout is 300 seconds per operation. A timeout raises `TimeoutError`. Cancelling a wait or reaching its deadline does not cancel the submitted systemd job.
