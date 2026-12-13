
import asyncio
class mockCounterParty:

    def __init__(self, drop_after: int | None = None) -> None:
        self.drop_after = drop_after
        self.recieved = bytearray()
        self.connection_count = 0
        #async context manager
        self._server:asyncio.Server | None = None

    async def __aenter__(self)->"MockCounterParty":
        print("[CONTEXT] Entering")
        await self.start()
        print("[CONTEXT] Returning self")
        return self

    async def __aexit__(self,exc_type,exc_val, exc_tb)->None:
        await self.stop()


    @property
    def port(self)-> int:
        if self._server is None or not self._server.sockets:
            raise RuntimeError("Server is not running")
        return self._server.sockets[0].getsockname()[1]

    async def start(self)-> None:
        print("[SERVER] Starting")
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        print("[SERVER] Listening")

    #private method
    async def _handle(self, reader: asyncio.StreamReader,writer: asyncio.StreamWriter)-> None:
        print("[HANDLER] Task started")
        self.connection_count += 1
        sent = 0
        try:
            while True:
                print("[HANDLER] Waiting for bytes")
                chunk = await reader.read(4096)
                print(f"[HANDLER] Received: {chunk}")
                if not chunk:
                    return
                self.recieved+= chunk
                writer.write(chunk)
                await writer.drain()
                sent += len(chunk)
                if self.drop_after is not None and sent >=self.drop_after:
                    return

        except asyncio.CancelledError:
            raise
        except OSError:
            pass
        finally:

            writer.close()
            try:
                await writer.wait_closed()
                print("[HANDLER] Task finished")
            except OSError:
                pass

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
