"""Render the audit result as Markdown, JSON and a short terminal summary."""
from __future__ import annotations

import json
from typing import Any, Dict, List


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _fmt_example(ex: Any) -> str:
    if isinstance(ex, list) and ex and isinstance(ex[0], list):
        return "; ".join(f"{s}[{r}]" for s, r in ex)
    if isinstance(ex, list):
        return "{" + ", ".join(str(x) for x in ex) + "}"
    return str(ex)


def to_json(result: Dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


def to_markdown(result: Dict[str, Any]) -> str:
    L: List[str] = []
    src = result["source"]
    s = result["summary"]
    L.append(f"# yosr-data-check report: {src['name']}")
    L.append("")
    L.append(f"- Tool: yosr-data-check {result['version']}")
    L.append(f"- Source: {src['name']} ({'Hugging Face Hub' if src['kind'] == 'hub' else 'local'})")
    fmt = result["format"]
    L.append(f"- Format: {fmt['detected']} (requested: {fmt['requested']})")
    L.append(f"- Token counts: {result['tokens']['detail']}")
    if result["options"]["max_tokens"] is not None:
        L.append(f"- Max tokens: {result['options']['max_tokens']}")
    L.append(f"- Near-duplicate threshold: Jaccard >= {result['options']['near_duplicate_threshold']}")
    L.append(f"- Findings: **{s['error']} error**, **{s['warn']} warn**, **{s['info']} info**")
    L.append("")

    L.append("## Splits")
    L.append("")
    L.append("| Split | File | Rows |")
    L.append("|---|---|---:|")
    for name, info in result["splits"].items():
        L.append(f"| {name} | {_cell(info['file'])} | {info['rows']} |")
    L.append("")

    L.append("## Findings")
    L.append("")
    if not result["findings"]:
        L.append("No findings.")
    else:
        L.append("| Severity | Check | Split | Detail | Rows / examples |")
        L.append("|---|---|---|---|---|")
        for f in result["findings"]:
            where = f.get("split") or "/".join(f.get("splits", [])) or "-"
            if "rows" in f:
                rows = ", ".join(str(r) for r in f["rows"])
                if f.get("rows_truncated"):
                    rows += f", ... (+{f['rows_truncated']} more)"
            elif "examples" in f:
                rows = "; ".join(_fmt_example(e) for e in f["examples"][:10])
                if len(f["examples"]) > 10:
                    rows += f"; ... (+{len(f['examples']) - 10} more)"
            else:
                rows = ""
            L.append(f"| {f['severity']} | {f['check']} | {where} | {_cell(f['message'])} | {_cell(rows)} |")
    L.append("")
    L.append("Row numbers are 0-based positions among data rows (blank lines are skipped). Duplicate groups are shown as {row, row}; cross-split examples as split[row].")
    L.append("")

    L.append("## Length and token stats")
    L.append("")
    has_max = result["options"]["max_tokens"] is not None
    L.append("| Split | Count | Min | Median | p95 | Max | Mean |" + (" Over max |" if has_max else ""))
    L.append("|---|---:|---:|---:|---:|---:|---:|" + ("---:|" if has_max else ""))
    for name, st in result["length_stats"].items():
        line = f"| {name} | {st['count']} | {st['min']} | {st['median']} | {st['p95']} | {st['max']} | {st['mean']} |"
        if has_max:
            line += f" {st.get('over_max_tokens', 0)} |"
        L.append(line)
    L.append("")

    L.append("## Duplicates within splits")
    L.append("")
    L.append("| Split | Exact groups | Redundant copies | Near-dup groups | Rows in near-dup groups |")
    L.append("|---|---:|---:|---:|---:|")
    for name, d in result["duplicates"].items():
        L.append(f"| {name} | {d['exact_groups']} | {d['exact_extra_copies']} | {d['near_groups']} | {d['near_rows']} |")
    L.append("")

    if result["leakage"]:
        L.append("## Leakage across splits")
        L.append("")
        L.append("| Split pair | Exact prompts | Near prompts | Exact rows | Near rows |")
        L.append("|---|---:|---:|---:|---:|")
        for pair, e in result["leakage"].items():
            L.append(
                f"| {pair} | {e.get('exact_prompt', {}).get('groups', 0)} | {e.get('near_prompt', {}).get('pairs', 0)} |"
                f" {e.get('exact_row', {}).get('groups', 0)} | {e.get('near_row', {}).get('pairs', 0)} |"
            )
        L.append("")

    meta = result.get("metadata") or {}
    if meta:
        L.append("## License and dataset card")
        L.append("")
        L.append(f"- License: {meta.get('license') or 'not stated'}" + (f" ({meta['license_source']})" if meta.get("license_source") else ""))
        L.append(f"- LICENSE file: {meta.get('license_file') or 'missing'}")
        L.append(f"- README / dataset card: {meta.get('readme') or 'missing'}")
        L.append("")

    pii = result["pii"]
    L.append("## PII scan (regex only)")
    L.append("")
    L.append(pii["note"])
    L.append("")
    types = list(pii["totals"].keys()) or ["matches"]
    L.append("| Split | Rows with hits | " + " | ".join(types) + " |")
    L.append("|---|---:|" + "---:|" * len(types))
    for name, p in pii["by_split"].items():
        L.append(f"| {name} | {p['rows_with_hits']} | " + " | ".join(str(p["matches"].get(t, 0)) for t in types) + " |")
    L.append("")
    L.append("Only counts and row numbers are reported; matched values are never included.")
    L.append("")
    return "\n".join(L)


def to_terminal(result: Dict[str, Any], written: List[str]) -> str:
    s = result["summary"]
    lines = [f"yosr-data-check {result['version']}: {result['source']['name']}"]
    splits = ", ".join(f"{k} {v['rows']}" for k, v in result["splits"].items())
    lines.append(f"  splits: {splits}")
    lines.append(f"  format: {result['format']['detected']}   tokens: {result['tokens']['method']}")
    for f in result["findings"]:
        where = f.get("split") or "/".join(f.get("splits", []))
        tag = "[" + f["severity"] + "]"
        lines.append(f"  {tag:<7} {f['check']:<26} {where + ': ' if where else ''}{f['message']}")
    lines.append(f"  summary: {s['error']} error, {s['warn']} warn, {s['info']} info")
    for w in written:
        lines.append(f"  wrote {w}")
    return "\n".join(lines)
