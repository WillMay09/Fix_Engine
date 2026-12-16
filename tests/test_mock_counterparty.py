
import asyncio
from asyncio import timeout

import pytest

from mockCounterParty import mockCounterParty
##__aenter__ starts server
#OS assigns port
#server accepts connections
##__aexit__ closes connection

@pytest.mark.asyncio
async def test_server_lifecycle():
    counter_party = mockCounterParty()
    assert counter_party._server is None
    async with counter_party:
        assert counter_party._server is not None
        assert counter_party._server.is_serving()
        assert counter_party.port > 0
        assert counter_party.connection_count == 0
    assert counter_party._server is None

#connection established
@pytest.mark.asyncio
async def test_accepts_connection():
    counter_party = mockCounterParty()
    async with counter_party:
        reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1",
                                                                        counter_party.port), timeout=1)
        try:
            assert not writer.is_closing()
        finally:
            writer.close()
            await writer.wait_closed()

#counterparty echos exact amount of bytes back
@pytest.mark.asyncio
async def test_echoes_bytes():
    async with mockCounterParty() as counter_party:
        reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", counter_party.port),timeout=1)

        try:
            payload = b"hello world"
            writer.write(payload)
            await writer.drain()

            response = await asyncio.wait_for(reader.readexactly(len(payload)), timeout=1)
            assert response == payload
            assert counter_party.recieved == payload
            assert counter_party.connection_count == 1
        finally:
            writer.close()
            await writer.wait_closed()

#counterparty disconnects
@pytest.mark.asyncio
async def test_drops_connection():
    payload = b"hello world"
    async with mockCounterParty(drop_after=10) as counter_party:
        reader,writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1",
                                                                 counter_party.port), timeout=1)
        try:
            writer.write(payload)
            await writer.drain()
            response = await asyncio.wait_for(reader.readexactly(len(payload)), timeout=1)
            assert response == payload
            eof = await asyncio.wait_for(reader.read(4096),timeout=1)

            assert eof == b""
            assert counter_party.recieved == payload
        finally:
            writer.close()
            await writer.wait_closed()

@pytest.mark.asyncio
async def test_connection_counter():
    async with mockCounterParty() as counter_party:
        assert counter_party.connection_count == 0
        reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", counter_party.port), timeout=1)
        try:
            payload = b"hello world"
            writer.write(payload)
            await writer.drain()
            response = await asyncio.wait_for(reader.readexactly(len(payload)), timeout=1)
            assert response == payload
            assert counter_party.connection_count == 1
        finally:
            writer.close()
            await writer.wait_closed()



@pytest.mark.asyncio
async def test_context_manager_cleanup():

    counter_party = mockCounterParty()
    with pytest.raises(ValueError):
        async with counter_party:
            assert counter_party._server.is_serving()
            raise ValueError("Simulated Failure")

    assert counter_party._server is None

#logging to visualize the scheduling loop
@pytest.mark.asyncio
async def test_scheduling():

    async with mockCounterParty() as counter_party:
        print("[TEST] Context entered")
        reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", counter_party.port), timeout=1)
        try:
            print("[TEST] Client connected")
            payload = b"hello world"
            writer.write(payload)
            await writer.drain()
            print("[TEST] Waiting for echo")
            response = await asyncio.wait_for(reader.readexactly(len(payload)), timeout=1)
            print(f"[TEST] Response: {response}")
            assert counter_party.connection_count == 1

        finally:
            writer.close()
            await writer.wait_closed()













