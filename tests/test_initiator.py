import pytest

import asyncio

import socket

from collections.abc import Callable

from initiator import FixInitiator

from mockCounterParty import mockCounterParty

from unittest.mock import AsyncMock

from config import FixConfig
#verifies connection establishment process
@pytest.mark.asyncio
async def test_initiator_connects(config_factory):

    async with mockCounterParty() as counter_party:

        config = config_factory(
            port=counter_party.port,
        )
        initiator = FixInitiator(config)
        await initiator.start()
        try:
            await wait_until(
                lambda: initiator.successful_connects == 1
                and counter_party.connection_count == 1
            )
            assert initiator.connect_attempts == 1
            assert initiator.successful_connects == 1
            assert counter_party.connection_count == 1
        finally:
            await initiator.stop()

#verifies bytes are accumulating
@pytest.mark.asyncio
async def test_initiator_recieves_bytes(config_factory):
    async with mockCounterParty() as counter_party:
        config = config_factory(
            port=counter_party.port,
        )
        initiator = FixInitiator(config)
        recieved = bytearray()

        async def capture_bytes(chunk: bytes):
            recieved.extend(chunk)
        initiator.on_bytes = capture_bytes

        await initiator.start()

        try:
            await wait_until(lambda: initiator.successful_connects == 1)
            payload = b'hello world'
            await initiator.transport.send(payload)
            await wait_until(lambda: len(recieved) >= len(payload))
            assert recieved == payload
            assert counter_party.recieved == payload
        finally:
            await initiator.stop()

# verifies _connection_loop() survives the termination of _read_loop()
@pytest.mark.asyncio
async def test_initiator_reconnects(config_factory):
    async with mockCounterParty(drop_after=5) as counter_party:
        config = config_factory(
            port=counter_party.port,
            reconnect_interval=0.05
        )
        initiator = FixInitiator(config)
        await initiator.start()
        try:
            await wait_until(lambda: initiator.successful_connects == 1)
            await initiator.transport.send(b'hello world')
            await wait_until(lambda: initiator.successful_connects >=2
                             and counter_party.connection_count >=2)
            assert initiator.connect_attempts >= 2
            assert initiator.connect_attempts >= 2
            assert counter_party.connection_count >= 2
        finally:
            await initiator.stop()


@pytest.mark.asyncio
async def test_initiator_stop(config_factory):
    async with mockCounterParty() as counter_party:
        config = config_factory(
            port=counter_party.port,
        )
        initiator = FixInitiator(config)
        await initiator.start()
        try:
            await wait_until(lambda: initiator.successful_connects == 1
                             and counter_party.connection_count == 1)
            task = initiator._task

            await asyncio.wait_for(initiator.stop(), timeout=1)
            assert initiator._running is False
            assert initiator._task is None
            assert task.done()
        finally:
            await initiator.stop()

@pytest.mark.asyncio
async def test_initiator_multiple_start(config_factory):
    async with mockCounterParty() as counter_party:
        config = config_factory(
            port=counter_party.port,
        )
        initiator = FixInitiator(config)
        await initiator.start()

        try:
            original_task = initiator._task
            await initiator.start()
            await initiator.start()
            assert initiator._task is original_task
            await wait_until(lambda: counter_party.connection_count >= 1)
            assert initiator.connect_attempts == 1
            assert initiator.successful_connects ==1
            assert counter_party.connection_count ==1

        finally:
            await initiator.stop()


@pytest.mark.asyncio
async def test_repeated_stop(config_factory):
    async with mockCounterParty() as counter_party:
        config = config_factory(
            port=counter_party.port,
        )
        initiator = FixInitiator(config)

        await initiator.start()
        try:
            await wait_until(lambda: initiator.successful_connects == 1)
            original_task = initiator._task
            await asyncio.wait_for(
                initiator.stop(), timeout=2
            )

            await asyncio.wait_for(
                initiator.stop(), timeout=2
            )

            await asyncio.wait_for(
                initiator.stop(), timeout=2
            )

            assert initiator._running is False
            assert initiator._task is None
            assert original_task.done()
        finally:
            await initiator.stop()



@pytest.mark.asyncio
async def test_retry_after_connection_refusal(config_factory):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            #reserved the socket but never called listen
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
            config = config_factory(
                reconnect_interval=0.05,
            )
            initiator = FixInitiator(config)
            await initiator.start()
            try:
                await wait_until(lambda: initiator.connect_attempts >=3)
                assert initiator.successful_connects == 0
                assert initiator._running is True
                assert not initiator._task.done()

            finally:
                await initiator.stop()


@pytest.mark.asyncio
async def test_stop_during_backoff(config_factory):

    backoff_entered = asyncio.Event()
    async def tracked_sleep(delay: float):
        backoff_entered.set()
        await asyncio.sleep(delay)


    config = config_factory(
        reconnect_interval=60.0,
        max_reconnect_interval=60.0,
    )
    initiator = FixInitiator(config, sleep=tracked_sleep)
    initiator.transport.connect = AsyncMock(
        side_effect=ConnectionRefusedError("Simulated connection refusal")
    )
    await initiator.start()

    try:
        await asyncio.wait_for(backoff_entered.wait(),timeout=2.0)

        original_task = initiator._task

        await asyncio.wait_for(initiator.stop(), timeout=1)

        assert original_task.done()
        assert initiator._task is None
        assert initiator._running is False
        assert initiator.connect_attempts == 1
        assert initiator.successful_connects== 0

    finally:

        await initiator.stop()

@pytest.mark.asyncio
async def test_no_reconnection_after_stop(config_factory):
    async with mockCounterParty() as counter_party:
        config = config_factory(
            port=counter_party.port,
            reconnect_interval=0.05,
        )
        initiator = FixInitiator(config)
        await initiator.start()
        try:
            await wait_until(lambda: initiator.successful_connects == 1
                             and counter_party.connection_count == 1)
            original_task = initiator._task
            await initiator.stop()
            attempts = initiator.connect_attempts
            connections = counter_party.connection_count
            await asyncio.sleep(0.2)
            assert initiator.connect_attempts == attempts
            assert counter_party.connection_count == connections
            assert original_task.done()
            assert initiator._running is False
            assert initiator._task is None
        finally:
            await initiator.stop()



@pytest.mark.asyncio
async def test_exponential_backoff(config_factory):
    delays = []
    backoff_complete = asyncio.Event()
    block = asyncio.Event()
    async def fake_sleep(delay):
        delays.append(delay)
        if len(delays) >= 6:
            backoff_complete.set()
            #suspend until the initiator is cancelled
            await block.wait()
        else:
            await asyncio.sleep(0)

    config = config_factory(
        reconnect_interval=1.0,
        max_reconnect_interval=8.0
    )
    initiator = FixInitiator(config,sleep=fake_sleep)
    initiator.transport.connect = AsyncMock(side_effect=ConnectionRefusedError("Simulated connection refusal"))
    await initiator.start()
    try:
        await asyncio.wait_for(backoff_complete.wait(), timeout=2.0)
        assert delays == [
            1.0,
            2.0,
            4.0,
            8.0,
            8.0,
            8.0]
        assert initiator.connect_attempts == 6
        assert initiator.successful_connects == 0

    finally:
        await initiator.stop()














async def wait_until(predicate: Callable[[],bool], timeout:float=2.0, interval:float=0.01):

    async def poll():
        while not predicate():
            await asyncio.sleep(interval)
    await asyncio.wait_for(poll(), timeout)





