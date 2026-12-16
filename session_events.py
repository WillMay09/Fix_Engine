from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class MessageEvent:
    #fix message
    fields: dict[str, str]
    received_at: float

class TickEvent:
    now: float

type SessionEvent = MessageEvent | TickEvent


