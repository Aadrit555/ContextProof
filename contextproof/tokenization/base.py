"""Base tokenizer interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from contextproof.models import TokenizerIdentity


class BaseTokenizer(ABC):
    """Abstract token counter and encoder with explicit identity."""

    @abstractmethod
    def encode(self, text: str) -> list[int]:
        """Encode text into token IDs."""

    @abstractmethod
    def decode(self, token_ids: list[int]) -> str:
        """Decode token IDs back into text."""

    def count_tokens(self, text: str) -> int:
        """Return exact token count for text."""
        return len(self.encode(text))

    @abstractmethod
    def tokenizer_identity(self) -> TokenizerIdentity:
        """Return tokenizer backend, name, and revision."""
