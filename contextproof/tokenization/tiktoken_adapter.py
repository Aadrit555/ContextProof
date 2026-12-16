"""Tiktoken adapter for OpenAI-family encodings."""

from __future__ import annotations

from functools import lru_cache

import tiktoken

from contextproof.errors import TokenizerError
from contextproof.models import TokenizerIdentity
from contextproof.tokenization.base import BaseTokenizer


class TiktokenTokenizer(BaseTokenizer):
    """Tokenizer backed by tiktoken."""

    def __init__(self, encoding_name: str = "cl100k_base") -> None:
        self.encoding_name = encoding_name
        try:
            self._enc = tiktoken.get_encoding(encoding_name)
        except Exception as exc:
            raise TokenizerError(
                f"Failed to load tiktoken encoding '{encoding_name}': {exc}"
            ) from exc
        self._count_cached = lru_cache(maxsize=2048)(self._count_uncached)

    def _count_uncached(self, text: str) -> int:
        return len(self.encode(text))

    def count_tokens(self, text: str) -> int:
        return self._count_cached(text)

    def encode(self, text: str) -> list[int]:
        return self._enc.encode(text, disallowed_special=())

    def decode(self, token_ids: list[int]) -> str:
        return self._enc.decode(token_ids)

    def tokenizer_identity(self) -> TokenizerIdentity:
        return TokenizerIdentity(
            backend="tiktoken",
            name=self.encoding_name,
            revision=None,
            vocab_size=self._enc.n_vocab,
        )
