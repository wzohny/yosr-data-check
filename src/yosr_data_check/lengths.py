"""Token counting: a real tokenizer when available, otherwise a labeled chars/4 estimate."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple


class TokenizerError(Exception):
    pass


def approx_tokens(text: str) -> int:
    return math.ceil(len(text) / 4) if text else 0


def load_token_counter(tokenizer: Optional[str]) -> Tuple[Callable[[str], int], Dict[str, object]]:
    """Return (count_fn, description). Falls back to chars/4 only when no tokenizer was requested."""
    if not tokenizer:
        return approx_tokens, {
            "method": "approximate",
            "detail": "chars/4 estimate (no --tokenizer given); counts are approximate",
            "tokenizer": None,
        }
    try:
        from tokenizers import Tokenizer
    except ImportError as exc:
        raise TokenizerError(
            "--tokenizer needs the 'tokenizers' package: pip install 'yosr-data-check[tokenizer]'"
        ) from exc
    try:
        if Path(tokenizer).expanduser().is_file():
            tok = Tokenizer.from_file(str(Path(tokenizer).expanduser()))
            label = Path(tokenizer).name
        else:
            tok = Tokenizer.from_pretrained(tokenizer)
            label = tokenizer
    except Exception as exc:
        raise TokenizerError(f"could not load tokenizer {tokenizer!r}: {type(exc).__name__}") from exc

    # tokenizers >= 1.0 separates the editable Tokenizer from the CompiledTokenizer that encodes
    compiled = tok.compile() if hasattr(tok, "compile") and not hasattr(tok, "encode") else tok

    def count(text: str) -> int:
        return len(compiled.encode(text, add_special_tokens=False).ids)

    return count, {
        "method": "tokenizer",
        "detail": f"tokenized with {label} (content only, chat-template special tokens not included)",
        "tokenizer": label,
    }


def percentile_nearest_rank(sorted_values: List[int], p: float) -> int:
    if not sorted_values:
        return 0
    rank = max(1, math.ceil(p * len(sorted_values)))
    return sorted_values[min(rank, len(sorted_values)) - 1]


def summarize(values: List[int]) -> Dict[str, float]:
    if not values:
        return {"count": 0, "min": 0, "median": 0, "p95": 0, "max": 0, "mean": 0}
    s = sorted(values)
    n = len(s)
    median = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
    if isinstance(median, float) and median.is_integer():
        median = int(median)
    return {
        "count": n,
        "min": s[0],
        "median": median,
        "p95": percentile_nearest_rank(s, 0.95),
        "max": s[-1],
        "mean": round(sum(s) / n, 1),
    }
