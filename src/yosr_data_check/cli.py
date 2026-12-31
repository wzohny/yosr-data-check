"""Command line interface for yosr-data-check."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import __version__
from .audit import run_audit
from .lengths import TokenizerError
from .loading import LoadError, parse_split_files
from .report import to_json, to_markdown, to_terminal


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="yosr-data-check",
        description="Audit a supervised fine-tuning dataset before training: format, duplicates, "
        "split leakage, lengths, license/card and a regex PII scan.",
    )
    p.add_argument("target", help="Local .jsonl/.json/.parquet file, a folder of split files, or a Hugging Face dataset id (org/name)")
    p.add_argument("--split-files", nargs="+", metavar="NAME=FILE",
                   help="Map split names to files, e.g. train=train.jsonl val=val.jsonl test=test_apache2.jsonl")
    p.add_argument("--out", metavar="DIR", help="Write report.md and report.json to this folder")
    p.add_argument("--max-tokens", type=int, metavar="N", help="Flag rows longer than N tokens (would be truncated)")
    p.add_argument("--tokenizer", metavar="HF_ID_OR_FILE",
                   help="Tokenizer to count tokens (HF id or tokenizer.json). Default: chars/4 approximation")
    p.add_argument("--format", choices=["auto", "messages", "prompt-completion", "instruction"], default="auto",
                   help="SFT format (default: auto-detect per row)")
    p.add_argument("--fail-on", choices=["error", "warn", "never"], default="error",
                   help="Exit with code 1 when findings reach this severity (default: error)")
    p.add_argument("--near-threshold", type=float, default=0.8, metavar="J",
                   help="Jaccard threshold for near duplicates (default: 0.8)")
    p.add_argument("--revision", help="Hugging Face dataset revision (branch, tag or commit)")
    p.add_argument("--no-docs-check", action="store_true", help="Skip the license and dataset-card check")
    p.add_argument("--json", action="store_true", help="Print the JSON report to stdout instead of the summary")
    p.add_argument("--version", action="version", version=f"yosr-data-check {__version__}")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.max_tokens is not None and args.max_tokens <= 0:
        print("yosr-data-check: error: --max-tokens must be positive", file=sys.stderr)
        return 2
    if not 0 < args.near_threshold <= 1:
        print("yosr-data-check: error: --near-threshold must be in (0, 1]", file=sys.stderr)
        return 2
    try:
        split_files = parse_split_files(args.split_files)
        result = run_audit(
            args.target,
            split_files=split_files,
            fmt=args.format,
            max_tokens=args.max_tokens,
            tokenizer=args.tokenizer,
            near_threshold=args.near_threshold,
            revision=args.revision,
            check_docs=not args.no_docs_check,
        )
    except (LoadError, TokenizerError, ValueError) as exc:
        print(f"yosr-data-check: error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"yosr-data-check: error: {exc.strerror or exc}", file=sys.stderr)
        return 2

    written = []
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.md").write_text(to_markdown(result), encoding="utf-8")
        (out / "report.json").write_text(to_json(result), encoding="utf-8")
        written = [str(out / "report.md"), str(out / "report.json")]

    if args.json:
        sys.stdout.write(to_json(result))
    else:
        print(to_terminal(result, [Path(w).name if args.out else w for w in written]))
        if written:
            print(f"  report folder: {args.out}")

    s = result["summary"]
    if args.fail_on == "error" and s["error"]:
        return 1
    if args.fail_on == "warn" and (s["error"] or s["warn"]):
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
