"""Tokenizer abstraction and factory."""

from __future__ import annotations

from functools import lru_cache

from contextproof.errors import TokenizerError
from contextproof.tokenization.base import BaseTokenizer
from contextproof.tokenization.huggingface import HuggingFaceTokenizer
from contextproof.tokenization.tiktoken_adapter import TiktokenTokenizer


@lru_cache(maxsize=16)
def load_tokenizer(spec: str, revision: str | None = None) -> BaseTokenizer:
    """Load a tokenizer from 'tiktoken:<encoding>' or 'hf:<model_or_path>' or local path."""
    if spec.startswith("tiktoken:"):
        encoding = spec.split(":", 1)[1].strip()
        if not encoding:
            raise TokenizerError("Empty tiktoken encoding name")
        return TiktokenTokenizer(encoding_name=encoding)
    if spec.startswith("hf:"):
        model_id = spec.split(":", 1)[1].strip()
        if not model_id:
            raise TokenizerError("Empty Hugging Face tokenizer identifier")
        return HuggingFaceTokenizer(model_name_or_path=model_id, revision=revision)
    return HuggingFaceTokenizer(model_name_or_path=spec, revision=revision)


__all__ = [
    "BaseTokenizer",
    "HuggingFaceTokenizer",
    "TiktokenTokenizer",
    "load_tokenizer",
]
