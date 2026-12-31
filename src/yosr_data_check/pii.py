"""Regex-only PII scan. Returns counts and positions, never the matched values."""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

# Arabic-Indic and Eastern Arabic-Indic digits -> ASCII, one char to one char so offsets stay valid.
_DIGIT_MAP = {ord(c): str(i % 10) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹")}

EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])")
IPV4 = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?!\d|\.\d)")
IBAN = re.compile(r"(?<![A-Z0-9])[A-Z]{2}\d{2}[A-Z0-9]{11,30}(?![A-Z0-9])")
IBAN_SPACED = re.compile(r"(?<![A-Z0-9])[A-Z]{2}\d{2}(?: [A-Z0-9]{4}){2,7}(?: [A-Z0-9]{1,3})?(?![A-Z0-9])")
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
# International form (+966..., 00966...) or local GCC mobile forms.
PHONE_INTL = re.compile(r"(?<![\w+])(?:\+|00)\d{1,3}[\s.-]?(?:\(?\d{1,4}\)?[\s.-]?){1,4}\d{2,4}(?!\d)")
PHONE_LOCAL = re.compile(r"(?<!\d)(?:05\d{8}|0[1-467]\d{7}|5\d{8})(?!\d)")
# Saudi National ID starts with 1, Iqama with 2; both are 10 digits.
SAUDI_ID = re.compile(r"(?<!\d)[12]\d{9}(?!\d)")
# Other GCC national numbers: UAE 784-YYYY-NNNNNNN-C (15 digits), Kuwait civil ID (12 digits).
GCC_ID = re.compile(r"(?<!\d)(?:784\d{12}|[23]\d{11})(?!\d)")

PII_TYPES = ("email", "phone", "iban", "credit_card", "saudi_id_like", "gcc_id_like", "ipv4")

IBAN_LENGTHS = {
    "SA": 24, "AE": 23, "BH": 22, "KW": 30, "QA": 29, "OM": 23, "EG": 29, "JO": 30,
    "GB": 22, "DE": 22, "FR": 27, "NL": 18, "ES": 24, "IT": 27, "TR": 26, "CH": 21,
}


def _iban_ok(value: str) -> bool:
    v = value.replace(" ", "")
    expected = IBAN_LENGTHS.get(v[:2])
    if expected is not None and len(v) != expected:
        return False
    if len(v) < 15 or len(v) > 34:
        return False
    rearranged = v[4:] + v[:4]
    digits = "".join(str(int(c, 36)) for c in rearranged)
    return int(digits) % 97 == 1


def _luhn_ok(digits: str) -> bool:
    if len(set(digits)) == 1:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def scan_text(text: str) -> List[Tuple[str, int, int]]:
    """Return (type, start, end) spans. Overlaps are resolved by priority order."""
    t = text.translate(_DIGIT_MAP)
    spans: List[Tuple[str, int, int]] = []
    taken: List[Tuple[int, int]] = []

    def free(s: int, e: int) -> bool:
        return all(e <= a or s >= b for a, b in taken)

    def add(kind: str, s: int, e: int) -> None:
        spans.append((kind, s, e))
        taken.append((s, e))

    for m in EMAIL.finditer(t):
        add("email", m.start(), m.end())
    for rx in (IBAN, IBAN_SPACED):
        for m in rx.finditer(t):
            value = m.group(0)
            if rx is IBAN:
                # an unspaced IBAN may be followed by more letters/digits; try country lengths
                cands = [value]
                exp = IBAN_LENGTHS.get(value[:2])
                if exp is not None and len(value) > exp:
                    cands = [value[:exp], value]
            else:
                cands = [value]
            for cand in cands:
                end = m.start() + len(cand)
                if free(m.start(), end) and _iban_ok(cand):
                    add("iban", m.start(), end)
                    break
    for m in CARD.finditer(t):
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and free(m.start(), m.end()) and _luhn_ok(digits):
            add("credit_card", m.start(), m.end())
    for m in IPV4.finditer(t):
        if free(m.start(), m.end()):
            add("ipv4", m.start(), m.end())
    for rx in (PHONE_INTL, PHONE_LOCAL):
        for m in rx.finditer(t):
            digits = re.sub(r"\D", "", m.group(0))
            if 8 <= len(digits) <= 15 and free(m.start(), m.end()):
                add("phone", m.start(), m.end())
    for m in SAUDI_ID.finditer(t):
        if free(m.start(), m.end()):
            add("saudi_id_like", m.start(), m.end())
    for m in GCC_ID.finditer(t):
        if free(m.start(), m.end()):
            add("gcc_id_like", m.start(), m.end())
    spans.sort(key=lambda x: (x[1], x[0]))
    return spans


def count_types(spans: List[Tuple[str, int, int]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for kind, _, _ in spans:
        out[kind] = out.get(kind, 0) + 1
    return dict(sorted(out.items()))
