import pytest

from fix_messages import MSG_TYPE
from tests import _fixtures as fx

from fix_store import InMemoryStore
from fix_codec import FixParser

##fix_store = InMemoryStore()

parser = FixParser()


class TestMemoryStore:
    def test_fresh(self):
        store =fx.fresh()
        assert store.peek_sender_seq() ==1
        assert store.expected_target_seq() == 1
        assert store._messages == {}
    def test_mid_session_counters(self):
        store = fx.mid_session(5)
        assert store.peek_sender_seq() ==6
        assert store.expected_target_seq() ==1 #recieved nothing yet

    def test_sender_seq_increments(self):
        store = fx.fresh()
        assert store.next_sender_seq() == 1
        assert store.next_sender_seq() == 2
        assert store.next_sender_seq() == 3
        assert store.peek_sender_seq() == 4

    def test_peek_does_not_consume(self):
        store = fx.mid_session(5)
        #using peak does not increase sender_seq
        assert store.peek_sender_seq() ==6
        assert store.peek_sender_seq() == 6
        next_seq_message = store.peek_sender_seq()
        assert next_seq_message == store.peek_sender_seq()

    def test_resumed_counters_are_independent(self):
        store = fx.resumed(sender=47, target=31)
        assert store.peek_sender_seq() == 47
        assert store.expected_target_seq() == 31

    def test_consuming_sender_does_not_touch_target(self):
        store = fx.fresh()
        for _ in range(5):
            store.next_sender_seq()
        assert store.expected_target_seq() == 1



class TestPersistence:

    def test_every_saved_message_is_retrievable(self):
        store = fx.mid_session(7)
        for seq in range(1,8):
            assert store.get_message(seq) is not None

    def test_messages_round_trip_exactly(self):
        store = fx.mid_session(7, realistic=True)
        for seq in range(1,6):
            assert store.get_message(seq) == fx.order(seq)

    def test_unsaved_sequence_returns_none(self):
        store = fx.mid_session(6)
        assert store.get_message(7) is None
        assert store.get_message(0) is None
        assert store.get_message(-1) is None

    def test_save_overwrites(self):
        store = fx.fresh()
        store.save(1,fx.order(1))
        store.save(1, fx.order(2))

        assert store.get_message(1) == fx.order(2)


    def test_mixed_store_message_types(self):
        store = fx.mixed_admin_and_app()
        assert parser.parse(store.get_message(3))[35] == MSG_TYPE.HEARTBEAT
        assert parser.parse(store.get_message(2))[35] == MSG_TYPE.NEW_ORDER_SINGLE


class TestGetRange:

    def test_full_range(self):
        store = fx.mid_session(7)
        assert len(store.get_range(1, 7))==7

    def test_subrange_is_inclusive(self):
        store = fx.mid_session(6)
        messages = store.get_range(2,5)
        assert len(messages)==4
        assert [seq for seq, _ in messages] == [2,3,4,5]

    def test_zero_end_means_everything_from_begin(self):
        store = fx.mid_session(7)
        assert [seq for seq, _ in store.get_range(4,0)]==[4,5,6,7]

    def test_empty_store_returns_empty_list(self):
        store = fx.fresh()
        messages =store.get_range(1,6)
        assert messages == []

    def test_range_outside_messages_length(self):
        store = fx.mid_session(4)

        assert store.get_range(5,7) == []

    def test_single_message_range(self):
        store = fx.mid_session(4)
        assert [seq for seq, _ in store.get_range(2,2)] == [2]

    def test_results_are_in_ascending_order_regardless_of_insertion(self):
        store = fx.fresh()
        for seq in (5,1,3,2,4):
            store.save(seq, fx.opaque(seq))
        assert [seq for seq, _ in store.get_range(1,5)] == [1,2,3,4,5]

class TestGapMessages:

   def test_holes_return_none(self):
        store = fx.with_gaps()
        assert store.get_message(1) is not None
        assert store.get_message(2) is None
        assert store.get_message(3) is not None
        assert store.get_message(4) is None
        assert store.get_message(5) is None
        assert store.get_message(6) is not None

   def test_counter_advanced_past_the_holes(self):
       store = fx.with_gaps()
       assert store.peek_sender_seq() == 7
       assert sorted(store._messages) == [1,3,6]

   def test_range_omits_holes(self):
       store = fx.with_gaps()
       messages = store.get_range(1,6)
       assert len(messages)==3
       assert [seq for seq, _ in messages] == [1,3,6]
       assert all(raw is not None for _, raw in messages)

   def test_caller_derives_the_holes(self):
       store = fx.with_gaps()
       present = {seq for seq, _ in store.get_range(1,6)}
       assert [s for s in range(1,7) if s not in present] == [2,4,5]


class testReset:
    def test_reset_clears_everything(self):
        store = fx.mid_session(5)
        store.set_expected_target_seq(9)
        store.reset()
        assert store.peek_sender_seq() == 1
        assert store.expected_target_seq() == 1
        assert store._messages == {}

    def test_after_reset_matches_fresh(self):
        store, clean = fx.after_reset(), fx.fresh()
        assert store.peek_sender_seq() == clean.peek_sender_seq()
        assert store.expected_target_seq() == clean.expected_target_seq()
        assert store._messages == clean._messages

    def test_reset_from_a_resumed_session(self):
        """Logon 141=Y on a session that was mid-day. High counters must go
        all the way back to 1, not to some remembered baseline."""
        store = fx.resumed(sender=47, target=31)
        store.reset()
        assert store.peek_sender_seq() == 1
        assert store.expected_target_seq() == 1
        assert store.get_range(1, 0) == []

class TestEdgeCases:

    @pytest.mark.parametrize("begin", [0,-1,-99], ids=["zero", "negative", "very_negative"])
    def test_begin_below_one_is_not_valid_reqest(self, begin):
        store = fx.mid_session(5)
        with pytest.raises(ValueError, match="egin"):
            store.get_range(begin, 4)

    def test_inverted_range_returns_empty(self):
        store = fx.mid_session(5)
        assert store.get_range(4,2) == []

    def test_very_large_message(self):
        store = fx.fresh()
        big = fx.raw(MSG_TYPE.NEW_ORDER_SINGLE, 1, {58: "x" * 50_000})
        store.save(1, big)
        assert len(store.get_message(1)) > 50_000
        assert parser.parse(store.get_message(1))[58] == "x" * 50_000


    def test_store_is_bytes_in_bytes_out(self):
        store = fx.fresh()
        store.save(1,b"\x00\xff")
        assert store.get_message(1) == b"\x00\xff"

    def test_messages_dict_is_not_shared_between_instances(self):
        a, b = fx.fresh(), fx.fresh()
        a.save(1, b"only-a")
        assert a.get_message(1) == b"only-a"
        assert b._messages =={}





