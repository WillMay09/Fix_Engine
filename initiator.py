
import asyncio
import logging

from tcp_transport import TcpTransport
from config import FixConfig

log = logging.getLogger(__name__)


class FixInitiator:
    """Coordinator of the connection, Owns the connection lifecycle"""
    def __init__(self, config: FixConfig):
        self.config = config
        self.transport = TcpTransport(chunk_size=config.read_chunk_size)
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

