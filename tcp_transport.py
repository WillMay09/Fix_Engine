import asyncio




class TransportClosed(Exception):
    "peer closed connection"

class TcpTransport:
    def __init__(self, chunk_size: int = 4096) -> None:
        self._reader: asyncio.StreamReader | None= None
        self._writer: asyncio.StreamWriter | None = None
        self._chunk_size = chunk_size

    @property
    def connected(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def connect(self, host: str, port: int, timeout: float) -> None:
        #wrapper to include a timeout
        self._reader, self._writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout)

    async def send(self, data: bytes) -> None:
        if self._writer is None:
            raise TransportClosed("send a closed transport")
        self._writer.write(data)
        await self._writer.drain()

    async def recieve(self) -> bytes:
        if self._reader is None:
            raise TransportClosed("recieve a closed transport")
        return await self._reader.read(self._chunk_size)

    async def close(self) -> None:
        writer,self._writer, self._reader = self._writer, None, None
        if writer is None or writer.is_closing():
            return
        writer.close()
        try:
            await writer.wait_closed()
        except (OSError, asyncio.CancelledError):
            pass
