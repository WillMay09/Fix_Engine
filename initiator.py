
import asyncio
import logging

from transport.tcp_transport import TcpTransport
from config import FixConfig

log = logging.getLogger(__name__)


class FixInitiator:
    """Coordinator of the connection, Owns the connection lifecycle"""
    def __init__(self, config: FixConfig, sleep=asyncio.sleep):
        self.config = config
        self.transport = TcpTransport(chunk_size=config.read_chunk_size)
        self._sleep = sleep
        self._running = False
        self._task: asyncio.Task | None = None
        self.connect_attempts = 0
        self.successful_connects = 0

    async def start(self)-> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._connection_loop())


    async def stop(self)-> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        await self.transport.close()

    async def _connection_loop(self) -> None:
        backoff = self.config.reconnect_interval
        while self._running:
            try:
                self.connect_attempts += 1

                await self.transport.connect(host=self.config.host, port=self.config.port, timeout=self.config.connect_timeout)
                self.successful_connects += 1
                backoff = self.config.reconnect_interval
                await self._read_loop()
            except asyncio.CancelledError:
                raise
            except OSError as exc:
                log.warning("Connection failed %s, retrying in %s seconds...", exc, backoff)
            finally:
                await self.transport.close()
            if not self._running:
                break
            #used for a custom coroutine
            await self._sleep(backoff)
            backoff = min(backoff*2, self.config.max_reconnect_interval )


    async def _read_loop(self)->None:
        while True:
            chunk = await self.transport.recieve()
            if not chunk:
                raise ConnectionResetError("peer closed the connection")
            await self.on_bytes(chunk)

    async def on_bytes(self, chunk: bytes) -> None:
        log.debug("Received %d bytes chunk", len(chunk))


