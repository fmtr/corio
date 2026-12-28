import asyncio

from corio import aio


def test_is_async_detects_coroutine_functions():
    async def coroutine():
        pass

    def regular():
        pass

    assert aio.is_async(coroutine) is True
    assert aio.is_async(regular) is False


def test_ensure_loop_returns_the_current_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        assert aio.ensure_loop() is loop
    finally:
        asyncio.set_event_loop(None)
        loop.close()


def test_ensure_loop_installs_a_loop_when_none_is_current():
    asyncio.set_event_loop(None)

    try:
        loop = aio.ensure_loop()
        assert isinstance(loop, asyncio.AbstractEventLoop)
        assert aio.ensure_loop() is loop
    finally:
        loop.close()
        asyncio.set_event_loop(None)
