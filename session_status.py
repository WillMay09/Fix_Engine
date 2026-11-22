from enum import Enum, auto


class SessionStatus(Enum):

    DISCONNECTED = auto()
    CONNECTED = auto()
    LOGON_SENT = auto()
    LOGGED_ON = auto()
    LOGOUT_SENT = auto()
    CLOSED = auto()
