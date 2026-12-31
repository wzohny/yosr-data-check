"""Run all v0.1 checks and collect a deterministic report."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple

from . import __version__
from .formats import FORMATS, normalize_row
from .lengths import load_token_counter, summarize
from .loading import Source, ordered_splits, read_split, resolve_source
from .metadata import check_metadata
from .pii import PII_TYPES, count_types, scan_text
from .similarity import (
    DEFAULT_THRESHOLD,
    NearIndex,
    exact_groups,
    exact_key,
    exact_pairs_set,
    near_groups,
)

SEVERITIES = ("error", "warn", "info")
MAX_LISTED = 50


def _rows_listed(rows: List[int]) -> Dict[str, Any]:
    rows = sorted(set(rows))
    out: Dict[str, Any] = {"rows": rows[:MAX_LISTED]}
    if len(rows) > MAX_LISTED:
        out["rows_truncated"] = len(rows) - MAX_LISTED
    return out


class Report:
    def __init__(self) -> None:
        self.findings: List[Dict[str, Any]] = []

    def add(self, severity: str, check: str, message: str, split: Optional[str] = None, **extra: Any) -> None:
        f: Dict[str, Any] = {"severity": severity, "check": check, "message": message}
        if split is not None:
            f["split"] = split
        f.update(extra)
        self.findings.append(f)


def _fmt_groups(groups: List[List[Tuple[str, int]]], same_split: bool) -> List[Any]:
    if same_split:
        return [[r for _, r in g] for g in groups[:MAX_LISTED]]
    return [[[s, r] for s, r in g] for g in groups[:MAX_LISTED]]


def run_audit(
    target: str,
    split_files: Optional[Dict[str, str]] = None,
    fmt: str = "auto",
    max_tokens: Optional[int] = None,
    tokenizer: Optional[str] = None,
    near_threshold: float = DEFAULT_THRESHOLD,
    revision: Optional[str] = None,
    check_docs: bool = True,
) -> Dict[str, Any]:
    if fmt != "auto" and fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r}; choose auto, {', '.join(FORMATS)}")
    src: Source = resolve_source(target, split_files, revision)
    count_tokens, token_info = load_token_counter(tokenizer)
    rep = Report()
    split_names = ordered_splits(src.files)

    splits_info: Dict[str, Any] = {}
    norm: Dict[str, Dict[int, Any]] = {}  # split -> row -> Normalized (parsed rows only)
    fmt_counter: Counter = Counter()

    for name in split_names:
        sd = read_split(name, src.files[name], src.labels[name])
        info: Dict[str, Any] = {"file": sd.label, "rows": len(sd.rows)}
        if sd.blank_lines:
            info["blank_lines_skipped"] = sd.blank_lines
        splits_info[name] = info
        norm[name] = {}
        if sd.file_error:
            rep.add("error", "format.file", sd.file_error, name)
            continue
        parse_bad = [r.index for r in sd.rows if r.parse_error]
        if parse_bad:
            rep.add("error", "format.parse", f"{len(parse_bad)} row(s) do not parse as JSON", name,
                    count=len(parse_bad), **_rows_listed(parse_bad))
        by_code: Dict[Tuple[str, str, str], List[int]] = defaultdict(list)
        unknown: Dict[str, List[int]] = defaultdict(list)
        for r in sd.rows:
            if r.parse_error:
                continue
            n = normalize_row(r.value, fmt)
            norm[name][r.index] = n
            fmt_counter[n.fmt] += 1
            seen_codes = set()
            for iss in n.issues:
                key = (iss.severity, iss.code, iss.message if iss.code != "format.message_keys" else "message has extra keys")
                if key in seen_codes:
                    continue
                seen_codes.add(key)
                by_code[key].append(r.index)
            for k in n.unknown_keys:
                unknown[k].append(r.index)
        for (sev, code, msg), rows in sorted(by_code.items()):
            rep.add(sev, code, f"{len(rows)} row(s): {msg}", name, count=len(rows), **_rows_listed(rows))
        if unknown:
            keys = {k: len(v) for k, v in sorted(unknown.items())}
            rows_any = sorted({i for v in unknown.values() for i in v})
            rep.add("warn", "format.unknown_keys",
                    f"{len(rows_any)} row(s) have keys outside the detected format: " + ", ".join(f"{k} ({c})" for k, c in keys.items()),
                    name, count=len(rows_any), keys=keys, **_rows_listed(rows_any))
        info["parsed_rows"] = len(norm[name])

    detected = fmt if fmt != "auto" else (fmt_counter.most_common(1)[0][0] if fmt_counter else "unknown")

    # ---- duplicates within each split
    dup_summary: Dict[str, Any] = {}
    for name in split_names:
        rows = norm[name]
        full_items = [((name, i), n.cmp_full) for i, n in sorted(rows.items())]
        eg = exact_groups(full_items)
        idx = NearIndex(near_threshold)
        for item, text in full_items:
            idx.add(item, text)
        ng = near_groups(idx, [it for it, _ in full_items], exact_pairs_set(eg))
        exact_rows = sum(len(g) for g in eg)
        near_rows = sum(len(g) for g in ng)
        dup_summary[name] = {
            "exact_groups": len(eg),
            "exact_rows": exact_rows,
            "exact_extra_copies": exact_rows - len(eg),
            "near_groups": len(ng),
            "near_rows": near_rows,
        }
        if eg:
            rep.add("warn", "duplicates.exact",
                    f"{len(eg)} group(s) of exact duplicate rows ({exact_rows - len(eg)} redundant copies)",
                    name, groups=len(eg), rows_involved=exact_rows, examples=_fmt_groups(eg, True))
        if ng:
            rep.add("warn", "duplicates.near",
                    f"{len(ng)} group(s) of near-duplicate rows (estimated Jaccard >= {near_threshold}, not exact)",
                    name, groups=len(ng), rows_involved=near_rows, examples=_fmt_groups(ng, True))

    # ---- leakage across splits
    leak_summary: Dict[str, Any] = {}
    pairs = [(a, b) for i, a in enumerate(split_names) for b in split_names[i + 1 :]]
    for kind in ("prompt", "row"):
        keys: Dict[str, Dict[str, List[Tuple[str, int]]]] = {}
        index = NearIndex(near_threshold)
        for name in split_names:
            d: Dict[str, List[Tuple[str, int]]] = defaultdict(list)
            for i, n in sorted(norm[name].items()):
                text = n.cmp_prompt if kind == "prompt" else n.cmp_full
                d[exact_key(text)].append((name, i))
                index.add((name, i), text)
            keys[name] = d
        for a, b in pairs:
            label = f"{a}/{b}"
            entry = leak_summary.setdefault(label, {})
            exact_hits: List[List[Any]] = []
            exact_pairs: set = set()
            shared = sorted(set(keys[a]) & set(keys[b]))
            for k in shared:
                left = keys[a][k]
                right = keys[b][k]
                for x in left:
                    for y in right:
                        exact_pairs.add(frozenset((x, y)))
                exact_hits.append([[s, r] for s, r in left + right])
            b_rows_exact = sorted({r for k in shared for _, r in keys[b][k]})
            near_hits: List[List[Any]] = []
            b_rows_near: set = set()
            for i in sorted(norm[b]):
                item = (b, i)
                for other in sorted(index.candidates(item)):
                    if other[0] != a:
                        continue
                    if frozenset((item, other)) in exact_pairs:
                        continue
                    if index.similar(item, other) is not None:
                        near_hits.append([[a, other[1]], [b, i]])
                        b_rows_near.add(i)
            entry[f"exact_{kind}"] = {"groups": len(exact_hits), f"{b}_rows": len(b_rows_exact)}
            entry[f"near_{kind}"] = {"pairs": len(near_hits), f"{b}_rows": len(b_rows_near)}
            what = "prompts" if kind == "prompt" else "full rows"
            if exact_hits:
                rep.add("error", f"leakage.exact_{kind}",
                        f"{len(exact_hits)} {what} appear in both {a} and {b} ({len(b_rows_exact)} {b} row(s))",
                        None, splits=[a, b], groups=len(exact_hits), examples=exact_hits[:MAX_LISTED])
            if near_hits:
                rep.add("warn", f"leakage.near_{kind}",
                        f"{len(near_hits)} near-duplicate {what} pair(s) between {a} and {b} ({len(b_rows_near)} {b} row(s), Jaccard >= {near_threshold})",
                        None, splits=[a, b], pairs=len(near_hits), examples=near_hits[:MAX_LISTED])

    # ---- lengths
    length_stats: Dict[str, Any] = {}
    for name in split_names:
        vals: List[int] = []
        over: List[int] = []
        for i, n in sorted(norm[name].items()):
            c = count_tokens(n.full)
            vals.append(c)
            if max_tokens is not None and c > max_tokens:
                over.append(i)
        st = summarize(vals)
        if max_tokens is not None:
            st["over_max_tokens"] = len(over)
        length_stats[name] = st
        if over:
            approx = " (approximate)" if token_info["method"] == "approximate" else ""
            rep.add("warn", "length.over_max_tokens",
                    f"{len(over)} row(s) exceed --max-tokens {max_tokens}{approx} and would be truncated", name,
                    count=len(over), **_rows_listed(over))

    # ---- license and card
    meta: Dict[str, Any] = {}
    if check_docs:
        meta = check_metadata(src)
        where = "the dataset repository" if src.kind == "hub" else "the folder next to the data"
        if meta.get("card_error"):
            rep.add("warn", "card.unreadable", f"could not read dataset card metadata from the Hub ({meta['card_error']})")
        if not meta.get("license") and not meta.get("license_file"):
            rep.add("warn", "license.missing", f"no license found: no license in card metadata and no LICENSE file in {where}")
        elif not meta.get("license"):
            rep.add("info", "license.file_only", f"LICENSE file present ({meta['license_file']}) but no license name in card metadata")
        if not meta.get("readme"):
            rep.add("warn", "card.missing", f"no README / dataset card found in {where}")

    # ---- PII regex scan
    pii_by_split: Dict[str, Any] = {}
    pii_total: Counter = Counter()
    for name in split_names:
        per_type_rows: Dict[str, List[int]] = defaultdict(list)
        per_type_count: Counter = Counter()
        rows_hit: List[int] = []
        for i, n in sorted(norm[name].items()):
            spans = scan_text(n.scan_text)
            if not spans:
                continue
            rows_hit.append(i)
            for kind, c in count_types(spans).items():
                per_type_count[kind] += c
                per_type_rows[kind].append(i)
        pii_total.update(per_type_count)
        pii_by_split[name] = {
            "rows_with_hits": len(rows_hit),
            "matches": dict(sorted(per_type_count.items())),
            "rows_by_type": {k: sorted(v)[:MAX_LISTED] for k, v in sorted(per_type_rows.items())},
        }
        if rows_hit:
            detail = ", ".join(f"{k}: {v}" for k, v in sorted(per_type_count.items()))
            rep.add("warn", "pii.regex", f"{len(rows_hit)} row(s) contain regex PII candidates ({detail}); values are not shown",
                    name, count=len(rows_hit), matches=dict(sorted(per_type_count.items())), **_rows_listed(rows_hit))

    order = {s: i for i, s in enumerate(SEVERITIES)}
    split_pos = {s: i for i, s in enumerate(split_names)}
    rep.findings.sort(key=lambda f: (order[f["severity"]], f["check"], split_pos.get(f.get("split", ""), 99), f.get("splits", []), f["message"]))
    sev_counts = {s: sum(1 for f in rep.findings if f["severity"] == s) for s in SEVERITIES}

    return {
        "tool": "yosr-data-check",
        "version": __version__,
        "source": {"kind": src.kind, "name": src.display, **({"revision": src.revision} if src.revision else {})},
        "format": {"requested": fmt, "detected": detected, "rows_by_format": dict(sorted(fmt_counter.items()))},
        "splits": splits_info,
        "options": {"max_tokens": max_tokens, "near_duplicate_threshold": near_threshold},
        "tokens": token_info,
        "length_stats": length_stats,
        "duplicates": dup_summary,
        "leakage": leak_summary,
        "metadata": meta,
        "pii": {
            "method": "regex-only",
            "note": "Regex-only scan: incomplete by design. It misses names, addresses and unusual formats, and it can flag look-alike numbers. Matched values are never written to reports.",
            "totals": {k: pii_total.get(k, 0) for k in PII_TYPES if pii_total.get(k)},
            "by_split": pii_by_split,
        },
        "summary": sev_counts,
        "findings": rep.findings,
    }
