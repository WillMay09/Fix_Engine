import asyncio
import time
import logging

from session_events import SessionEvent, MessageEvent, TickEvent
from transport.tcp_transport import TcpTransport
from codec.fix_codec import FixParser, FixFramer
from collections.abc import Callable
from fix_session import FixSession
log = logging.getLogger(__name__)

class SessionRunner:

    def __init__(self, parser: FixParser, framer: FixFramer, transport: TcpTransport,session: FixSession, tick_interval: float=0.5, clock: Callable[[],float]=time.monotonic) ->None:
        self.FixParser = FixParser
        self.framer = framer
        self.transport = transport
        self.session = session
        if tick_interval <= 0:
            raise ValueError("tick_interval must be positive")

        self.tick_interval = tick_interval
        self._clock = clock




    async def _read_loop(self, framer:FixFramer, events: asyncio.Queue[SessionEvent])->None:
       while True:
           chunk = await self.transport.receive()
           if not chunk:
               raise ConnectionResetError('Peer closed the connection')
           await self._on_bytes(chunk,framer,events)


    async def _on_bytes(self, chunk:bytes, framer:FixFramer, events:asyncio.Queue[SessionEvent]) -> None:
        for raw_message in framer.feed(chunk):
            fields = self.codec.parse(raw_message)

            event = MessageEvent(fields=fields, recieved_at=self._clock())

            await events.put(event)


    async def _tick_loop(self, events:asyncio.Queue[SessionEvent])->None:
        while True:
            await asyncio.sleep(self.tick_interval)
            event = TickEvent(now=self._clock())
            await events.put(event)

    async def _event_loop(self, events:asyncio.Queue[SessionEvent])-> None:
        while True:
            event = await events.get()
            try:
                await self._dispatch_event(event)
            finally:
                events.task_done()

    def _dispatch_event(self):

    def _send_messages(self):

    def _cleanup(self):

