"""Deterministic exact and near-duplicate detection (pure Python MinHash + LSH)."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

NUM_PERM = 64
BANDS = 16  # 16 bands x 4 rows: candidate threshold around Jaccard 0.5
ROWS_PER_BAND = NUM_PERM // BANDS
SHINGLE_WORDS = 3
SHINGLE_CHARS = 5
SHORT_TEXT_WORDS = 6
DEFAULT_THRESHOLD = 0.8
_MASK = (1 << 61) - 1  # Mersenne prime 2^61 - 1
_MAX_HASH = (1 << 32) - 1

_WS = re.compile(r"\s+")
_TOKEN = re.compile(r"\w+", re.UNICODE)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return _WS.sub(" ", text).strip()


def exact_key(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def shingles(text: str) -> Set[int]:
    norm = normalize_text(text).lower()
    words = _TOKEN.findall(norm)
    out: Set[int] = set()
    if len(words) >= SHORT_TEXT_WORDS:
        for i in range(len(words) - SHINGLE_WORDS + 1):
            s = "w:" + " ".join(words[i : i + SHINGLE_WORDS])
            out.add(int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=4).digest(), "little"))
    else:
        compact = norm.replace(" ", "")
        if len(compact) < SHINGLE_CHARS:
            if compact:
                out.add(int.from_bytes(hashlib.blake2b(("c:" + compact).encode("utf-8"), digest_size=4).digest(), "little"))
        for i in range(len(compact) - SHINGLE_CHARS + 1):
            s = "c:" + compact[i : i + SHINGLE_CHARS]
            out.add(int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=4).digest(), "little"))
    return out


def _coefficients() -> List[Tuple[int, int]]:
    coeffs = []
    for i in range(NUM_PERM):
        a = int.from_bytes(hashlib.blake2b(f"yosr-a-{i}".encode(), digest_size=8).digest(), "little") % (_MASK - 1) + 1
        b = int.from_bytes(hashlib.blake2b(f"yosr-b-{i}".encode(), digest_size=8).digest(), "little") % _MASK
        coeffs.append((a, b))
    return coeffs


_COEFFS = _coefficients()


def minhash(sh: Set[int]) -> Tuple[int, ...]:
    """MinHash signature. Uses the fact that h_i(x) = a_i*x + b_i is monotonic in x for
    x below the modulus, so the minimum is attained at the smallest shingle hashes."""
    if not sh:
        return tuple([_MAX_HASH] * NUM_PERM)
    ordered = sorted(sh)
    n = len(ordered)
    sig = []
    for a, b in _COEFFS:
        # values wrap once a*x + b >= _MASK; only shingles below the wrap point can win
        limit = (_MASK - b + a - 1) // a  # smallest x with a*x + b >= _MASK
        best = _MAX_HASH
        for x in ordered:
            if x >= limit:
                break
            h = (a * x + b) & _MAX_HASH
            if h < best:
                best = h
        # wrapped values are small; scan them only if they could beat the current best
        if best > 0:
            for x in ordered:
                if x < limit:
                    continue
                h = ((a * x + b) % _MASK) & _MAX_HASH
                if h < best:
                    best = h
                    if best == 0:
                        break
        sig.append(best)
    return tuple(sig)


def jaccard(a: Set[int], b: Set[int]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


class UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[Tuple, Tuple] = {}

    def find(self, x):
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if rb < ra:
                ra, rb = rb, ra
            self.parent[rb] = ra

    def groups(self) -> List[List]:
        out: Dict[Tuple, List] = {}
        for x in self.parent:
            out.setdefault(self.find(x), []).append(x)
        groups = [sorted(v) for v in out.values() if len(v) > 1]
        return sorted(groups)


class NearIndex:
    """LSH index over items identified by (split, row)."""

    def __init__(self, threshold: float = DEFAULT_THRESHOLD) -> None:
        self.threshold = threshold
        self.shingles: Dict[Tuple[str, int], Set[int]] = {}
        self.buckets: List[Dict[Tuple[int, ...], List[Tuple[str, int]]]] = [dict() for _ in range(BANDS)]
        self.sigs: Dict[Tuple[str, int], Tuple[int, ...]] = {}

    def add(self, item: Tuple[str, int], text: str) -> None:
        sh = shingles(text)
        self.shingles[item] = sh
        sig = minhash(sh)
        self.sigs[item] = sig
        for band in range(BANDS):
            key = sig[band * ROWS_PER_BAND : (band + 1) * ROWS_PER_BAND]
            self.buckets[band].setdefault(key, []).append(item)

    def candidates(self, item: Tuple[str, int], sig: Optional[Tuple[int, ...]] = None) -> Set[Tuple[str, int]]:
        sig = sig if sig is not None else self.sigs[item]
        out: Set[Tuple[str, int]] = set()
        for band in range(BANDS):
            key = sig[band * ROWS_PER_BAND : (band + 1) * ROWS_PER_BAND]
            out.update(self.buckets[band].get(key, ()))
        out.discard(item)
        return out

    def similar(self, a: Tuple[str, int], b: Tuple[str, int]) -> Optional[float]:
        j = jaccard(self.shingles[a], self.shingles[b])
        return j if j >= self.threshold else None


def exact_groups(items: Iterable[Tuple[Tuple[str, int], str]]) -> List[List[Tuple[str, int]]]:
    by_key: Dict[str, List[Tuple[str, int]]] = {}
    for item, text in items:
        by_key.setdefault(exact_key(text), []).append(item)
    groups = [sorted(v) for v in by_key.values() if len(v) > 1]
    return sorted(groups)


def near_groups(
    index: NearIndex,
    items: Sequence[Tuple[str, int]],
    skip_pairs: Optional[Set[frozenset]] = None,
) -> List[List[Tuple[str, int]]]:
    """Cluster near-duplicate items. Pairs already counted as exact duplicates are skipped."""
    uf = UnionFind()
    seen: Set[frozenset] = set()
    for item in items:
        for other in sorted(index.candidates(item)):
            pair = frozenset((item, other))
            if pair in seen:
                continue
            seen.add(pair)
            if skip_pairs and pair in skip_pairs:
                continue
            if index.similar(item, other) is not None:
                uf.union(item, other)
    return uf.groups()


def exact_pairs_set(groups: List[List[Tuple[str, int]]]) -> Set[frozenset]:
    out: Set[frozenset] = set()
    for g in groups:
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                out.add(frozenset((g[i], g[j])))
    return out
