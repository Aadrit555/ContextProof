"""Hugging Face AutoTokenizer adapter."""

from __future__ import annotations

from contextproof.errors import TokenizerError
from contextproof.models import TokenizerIdentity
from contextproof.tokenization.base import BaseTokenizer


class HuggingFaceTokenizer(BaseTokenizer):
    """Tokenizer backed by transformers.AutoTokenizer (optional dependency)."""

    def __init__(self, model_name_or_path: str, revision: str | None = None) -> None:
        self.model_name_or_path = model_name_or_path
        self.revision = revision
        try:
            from transformers import AutoTokenizer  # type: ignore[import-not-found]
        except ImportError as exc:
            raise TokenizerError(
                "Hugging Face tokenizer requested, but 'transformers' is not installed. "
                "Install with `pip install contextproof[hf]` or use `tiktoken:cl100k_base`."
            ) from exc
        try:
            self._tok = AutoTokenizer.from_pretrained(
                model_name_or_path,
                revision=revision,
                use_fast=True,
            )
        except Exception as exc:
            raise TokenizerError(
                f"Failed to load Hugging Face tokenizer '{model_name_or_path}': {exc}"
            ) from exc

    def encode(self, text: str) -> list[int]:
        return list(self._tok.encode(text, add_special_tokens=False))

    def decode(self, token_ids: list[int]) -> str:
        return str(self._tok.decode(token_ids, skip_special_tokens=True))

    def tokenizer_identity(self) -> TokenizerIdentity:
        return TokenizerIdentity(
            backend="huggingface",
            name=self.model_name_or_path,
            revision=self.revision,
            vocab_size=getattr(self._tok, "vocab_size", None),
        )
