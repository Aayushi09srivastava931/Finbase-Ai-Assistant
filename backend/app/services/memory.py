"""In-memory conversation history, used only to understand follow-up questions."""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class Turn:
    question: str  # the standalone form of what the customer asked
    answer: str


class ConversationMemory:
    def __init__(self, max_turns: int = 4, max_conversations: int = 500) -> None:
        self._max_turns = max_turns
        self._max_conversations = max_conversations
        self._conversations: OrderedDict[str, deque[Turn]] = OrderedDict()
        self._lock = Lock()

    def history(self, conversation_id: str) -> list[Turn]:
        with self._lock:
            return list(self._conversations.get(conversation_id, ()))

    def add(self, conversation_id: str, turn: Turn) -> None:
        with self._lock:
            turns = self._conversations.setdefault(conversation_id, deque(maxlen=self._max_turns))
            turns.append(turn)
            self._conversations.move_to_end(conversation_id)
            while len(self._conversations) > self._max_conversations:
                self._conversations.popitem(last=False)

    def reset(self, conversation_id: str) -> None:
        with self._lock:
            self._conversations.pop(conversation_id, None)
