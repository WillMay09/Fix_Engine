"""
 opaque(seq)   placeholder bytes. The store never parses what it holds, so
                store tests only need something distinguishable. Independent
                of fix_codec, so a codec bug cannot cascade into store
                failures.

  raw(...)      a real, parseable FIX message with correct BodyLength and
                CheckSum. Needed for session resend tests, because
                _handle_resend_request parses stored bytes to decide whether
                each one is an admin message (gap-fill) or an application
                message (resend with 43=Y).
"""

from __future__ import annotations

from codec.fix_codec import FixParser
from fix_messages import MSG_TYPE
from store.fix_store import InMemoryStore

_parser = FixParser()

SOH = b"\x01"
TS = "20261107-15:24:00.000"

# ─────────────────────────────────────────────────────────────────────────
# RAW MESSAGE BUILDERS
# ─────────────────────────────────────────────────────────────────────────

def raw(msg_type: str, seq: int, extra: dict[int,object] | None = None, sender: str = 'ME', target: str = 'YOU') -> bytes:
    """A valid, parseable FIX message. Use for session/resend fixtures.

        `extra` is a DICT, not **kwargs: FIX tags are ints and Python kwargs
        keys must be strings, so raw("D", 2, **{55: "CL"}) raises
        "TypeError: keywords must be strings". Same reason `inbound` below
        takes a dict.
        """

    fields = {35:msg_type, 49: sender, 56: target, 34: str(seq), 52: TS}

    for tag, value in (extra or {}).items():

        fields[tag] = str(value)

    return _parser.serialize(fields)

def opaque(seq: int) -> bytes:

    return f"msg{seq}".encode()

def order(seq: int, symbol: str="CL",side: str = "1",qty: int =100)-> bytes:
    """A NewOrderSingle — an APPLICATION message, so it gets RESENT."""
    return raw(MSG_TYPE.NEW_ORDER_SINGLE, 55,{11: f"ORD{seq}", 55: symbol, 54: side, 38: qty,
                40: "2", 44: "75.50", 60: TS})

def hb(seq: int) -> bytes:
    """A Heartbeat — an ADMIN message, so it gets GAP-FILLED, not resent."""

    return raw(MSG_TYPE.HEARTBEAT,seq)

def wire(b: bytes) -> str:
    """ SOH -> | for readable assertion output and debugging."""
    return b.replace(SOH, b"|").decode()

# ─────────────────────────────────────────────────────────────────────────
# STORE STATES — each returns a FRESH instance.
# ─────────────────────────────────────────────────────────────────────────

def fresh() -> InMemoryStore:
    """Brand new object,sender_seq = 1, target_seq = 1 """
    return InMemoryStore()

def mid_session(n:int=5, *,realistic:bool = False) -> InMemoryStore:
    """Sent 1..n, all application messages, nothing received.

        sender_seq = n+1, target_seq = 1
        """
    s = InMemoryStore()
    for i in range(1,n+1):
        s.save(s.next_sender_seq(),order(i) if realistic else opaque(i))
    return s

def mixed_admin_and_app()-> InMemoryStore:
    """THE gap-fill fixture. Sent 1-7; 3 and 5 are Heartbeats.

            1 app   2 app   3 ADMIN   4 app   5 ADMIN   6 app   7 app

        A ResendRequest for 1-7 must produce:
            1, 2, GapFill(34=3, 36=4), 4, GapFill(34=5, 36=6), 6, 7
        """
    s = InMemoryStore()
    admin = {3,5}
    for i in range(1,8):
        s.save(s.next_sender_seq(), hb(i) if i in admin else order(i))
    return s

def with_gaps()-> InMemoryStore:
    s = InMemoryStore()
    for i in range(1,7):
        seq = s.next_sender_seq()
        if seq in (1,3,6):
            s.save(seq, order(seq))
    return s

def after_reset() -> InMemoryStore:
    s = InMemoryStore()
    for i in range(1,5):
        seq = s.next_sender_seq()
        s.save(seq, order(seq))
    s.reset()
    return s


#mid day restart
def resumed(sender: int=47, target: int=31) -> InMemoryStore:
    s = InMemoryStore()
    s.set_sender_seq(sender)
    s.set_expected_target_seq(target)
    for i in range(sender-5,sender):
        s.save(i, order(i))

    return s


# ─────────────────────────────────────────────────────────────────────────
# INBOUND SEQUENCE STREAMS
#
# Each is a list of parsed field dicts, as they would arrive AFTER the
# framer and parser
# ─────────────────────────────────────────────────────────────────────────


def inbound(msg_type: str, seq: int, extra: dict[int, object] | None=None) -> dict[int, str]:
    f = {35: msg_type, 49: "YOU", 56: "ME", 34: str(seq),52: TS }
    for tag, value in (extra or {}).items():
        f[tag] = str(value)
    return f

def fresh()-> InMemoryStore:
    """Brand new. sender=1, target=1, empty log."""
    return InMemoryStore()


# ── normal flow: every seqnum as expected ──────────────────────────────
IN_ORDER = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    inbound(MSG_TYPE.HEARTBEAT, 2),
    inbound(MSG_TYPE.HEARTBEAT, 3),
    inbound(MSG_TYPE.NEW_ORDER_SINGLE, 4, {11: "A1", 55: "CL"}),
]

# ── gap: expected 2, got 5. Must send ResendRequest 7=2 16=0 and NOT
#    advance the inbound counter.
WITH_GAP = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    inbound(MSG_TYPE.HEARTBEAT, 5),
]

# ── low seqnum, no PossDup: fatal. Logout and disconnect.
DUPLICATE_LOW = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    inbound(MSG_TYPE.HEARTBEAT, 2),
    inbound(MSG_TYPE.HEARTBEAT, 2),  # 2 again, expected 3
]

# ── low seqnum WITH 43=Y: ignore silently, counter unchanged, no Logout.
POSS_DUP = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    inbound(MSG_TYPE.HEARTBEAT, 2),
    inbound(MSG_TYPE.HEARTBEAT, 2, {43: "Y", 122: TS}),
]

# ── SequenceReset-GapFill: jump the inbound counter to 36, and the generic
#    "increment on success" step must NOT clobber it.
GAPFILL_JUMP = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    inbound(MSG_TYPE.SEQUENCE_RESET, 2, {36: 10, 123: "Y", 43: "Y"}),
]

# ── Logon 141=Y: reset the store BEFORE validating this message's own 34=1,
#    or a session resuming at 47 reads it as a fatally low sequence number.
RESET_ON_LOGON = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30, 141: "Y"}),
]

# ── TestRequest: must be answered by a Heartbeat echoing 112.
TEST_REQUEST_PING = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    inbound(MSG_TYPE.TEST_REQUEST, 2, {112: "PING-1"}),
]

# ── counterparty asks us to resend. Pair with mixed_admin_and_app().
RESEND_ASK_ALL = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    inbound(MSG_TYPE.RESEND_REQUEST, 2, {7: 1, 16: 0}),
]

# ── wrong SenderCompID: Reject and/or Logout.
BAD_COMP_ID = [
    inbound(MSG_TYPE.LOGON, 1, {98: 0, 108: 30}),
    {**inbound(MSG_TYPE.HEARTBEAT, 2), 49: "IMPOSTOR"},
]

# ── parametrize-friendly tables ────────────────────────────────────────
# Shape: (name, stream). The name becomes the test id, so failures read as
# test_sequence_handling[with_gap] rather than [stream1].

SEQUENCE_STREAMS = [
    ("in_order", IN_ORDER),
    ("with_gap", WITH_GAP),
    ("duplicate_low", DUPLICATE_LOW),
    ("poss_dup", POSS_DUP),
    ("gapfill_jump", GAPFILL_JUMP),
    ("reset_on_logon", RESET_ON_LOGON),
    ("test_request_ping", TEST_REQUEST_PING),
    ("resend_ask_all", RESEND_ASK_ALL),
    ("bad_comp_id", BAD_COMP_ID),
]

# STORE_STATES = [
#     ("fresh", fresh),
#     ("mid_session", mid_session),
#     ("mixed_admin_and_app", mixed_admin_and_app),
#     ("with_gaps", with_gaps),
#     ("resumed", resumed),
#     ("after_reset", after_reset),
#     ("single", single),
# ]




