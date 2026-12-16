from __future__ import annotations


import json
from abc import ABC, abstractmethod
from pathlib import Path

##based on memoryStore https://github.com/quickfix-j/quickfixj/blob/master/quickfixj-core/src/main/java/quickfix/MemoryStore.java

class MessageStore(ABC):

   @abstractmethod
   def save(self, seq_num: int, raw: bytes) -> None:
       """Persist an outbound message by its MsgSeqNum."""

   @abstractmethod
   def get_range(self, begin: int, end: int) -> list[tuple[int, bytes]]:
       """Messages with begin <= seq <= end, ascending by seq.

               end == 0 means "through the highest sequence stored" (FIX's infinity).
               Gaps are possible — return what exists, let the caller gap-fill.
               """
   @abstractmethod
   def next_sender_seq(self) -> int:
    """Return the next outbound MsgSeqNum and increment. Starts at 1."""

   @abstractmethod
   def peek_sender_seq(self):
    """What next_sender_seq() would return, without consuming it."""

   @abstractmethod
   def set_sender_seq(self, sender_seq: int):
       "Sets _sender_seq to sender_seq(given value)."
   @abstractmethod
   def expected_target_seq(self) -> int:
       "retrieves current _target_seq from the store."

   @abstractmethod
   def set_expected_target_seq(self, seq_num: int) ->None:
       """Advance the inbound counter after accepting a message, or after a
               SequenceReset."""

   @abstractmethod
   def reset(self) -> None:
       """Wipe messages and set both counters to 1. This is Logon 141=Y."""



class InMemoryStore(MessageStore):

     def __init__(self):
         self._messages:dict[int, bytes] = {}
         self._sender_seq = 1
         self._target_seq = 1

     def save(self, seq_num: int, raw: bytes) -> None:
         self._messages[seq_num] = raw

     def get_range(self, begin: int, end: int) -> list[tuple[int, bytes]]:
         if begin < 1:
             raise ValueError(f"Begin must be >=1, got {begin}")
         # FIX infinity is 0
         if end == 0:
             end = max(self._messages, default=begin)
         section: list[tuple[int, bytes]] = []
         for seq_num in range(begin, end+1):
             if seq_num not in self._messages:
                 continue
             section.append((seq_num, self._messages[seq_num]))
         return section

     def get_message(self, seq_num: int) -> bytes:

         if seq_num not in self._messages:
             return None
         return self._messages[seq_num]

     @property
     def message_count(self)-> int:
         return len(self._messages)

     @property
     def stored_sequences(self) -> list[int]:
         return sorted(self._messages)

     def next_sender_seq(self) -> int:
         """Read-then-increment. The order matters: return the CURRENT value,
                 then advance. Returning self._sender_seq after incrementing would
                 skip 1 and every message would be off by one."""
         current = self._sender_seq
         self._sender_seq += 1
         return current

     def peek_sender_seq(self) -> int:
         return self._sender_seq

     def incr_sender_seq(self) -> None:
         self._sender_seq += 1

     def set_sender_seq(self, sender_seq: int)-> None:
         self._sender_seq = sender_seq

     def expected_target_seq(self) -> int:
         return self._target_seq

     def incr_target_seq(self) -> None:
         self._target_seq += 1

     def set_expected_target_seq(self, seq_num: int) -> None:
         self._target_seq = seq_num


     def reset(self)->None:
         self._sender_seq = 1
         self._target_seq = 1
         self._messages.clear()











