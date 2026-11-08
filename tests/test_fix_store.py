import pytest

from fix_messages import MSG_TYPE
from tests import _fixtures as fx

from fix_store import InMemoryStore

fix_store = InMemoryStore()



class TestMemoryStore:
    def test_fresh(self):
        store =fx.fresh()
        assert store is not None
        assert store.__class__ == InMemoryStore
        assert store._sender_seq == 1
        assert store._target_seq == 1

    def test_mid_session_counters(self):
        store = fx.mid_session(5)
        assert store.peek_sender_seq() ==6
        assert store.expected_target_seq() ==1 #recieved nothing yet



    # def test_mid_session(self):
    #     store =fx.mid_session()
    #     assert store is not None
    #     assert store.__class__ == InMemoryStore
    #
    # def test_mixed_admin_and_app(self) -> InMemoryStore:
    #     store = fx.mixed_admin_and_app()
    #     assert store is not None
    #     assert store.__class__ == InMemoryStore
    #     assert store.messages[MSG_TYPE.HEARTBEAT] == b'0'
    #     assert store.messages[MSG_TYPE.NEW_ORDER_SINGLE] == b'D'









    # def save(self, seq_num: int, raw: bytes) -> None:
    #     self.messages[seq_num] = raw
    #
    # def get_range(self, begin: int, end: int) -> list[tuple[int, bytes]]:
    #     section = []
    #     for seq_num in range(begin, end):
    #         if seq_num not in self.messages:
    #             continue
    #         range.section((seq_num, self.messages[seq_num]))
    #
    # def next_send_seq(self) -> int:
    #
    #     return self._sender_seq
    #
    # def peek_sender_seq(self):
    #     next_sender_seq = self._sender_seq
    #
    # def incr_next_sender_seq(self):
    #     self._sender_seq += 1
    #
    # def incr_target_seq(self):
    #     self._target_seq += 1
    #
    # def set_expected_target_seq(self, seq_num: int):
    #     self._target_seq = seq_num
    #
    # def reset(self) -> None:
    #     self._sender_seq = 1
    #     self._target_seq = 1
    #     self.messages.clear()