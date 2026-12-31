"""Locate and read dataset splits from local files, local folders or the HF Hub."""
from __future__ import annotations

import json
import os
import re

# Keep Hugging Face download progress bars out of stdout so --json stays parseable.
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DATA_SUFFIXES = (".jsonl", ".ndjson", ".json", ".parquet")
SPLIT_ORDER = ["train", "val", "test"]


class LoadError(Exception):
    """Raised when the input cannot be located or read at all."""


@dataclass
class RawRow:
    index: int  # 0-based position among data rows (blank lines are skipped)
    line: Optional[int]  # 1-based line number for JSONL, None otherwise
    value: Any = None
    parse_error: Optional[str] = None


@dataclass
class SplitData:
    name: str
    label: str  # file name or repo path, never an absolute path
    rows: List[RawRow] = field(default_factory=list)
    blank_lines: int = 0
    file_error: Optional[str] = None


@dataclass
class Source:
    kind: str  # "local" or "hub"
    display: str  # what goes into reports (no absolute paths)
    root: Path  # folder that holds the data files (for LICENSE/README lookup)
    files: Dict[str, Path] = field(default_factory=dict)  # split -> local path
    labels: Dict[str, str] = field(default_factory=dict)  # split -> display label
    repo_files: List[str] = field(default_factory=list)  # hub: all files in the repo
    repo_id: Optional[str] = None
    revision: Optional[str] = None


def split_name_for(filename: str) -> Optional[str]:
    stem = Path(filename).name.lower()
    for suf in DATA_SUFFIXES:
        if stem.endswith(suf):
            stem = stem[: -len(suf)]
            break
    else:
        return None
    if stem == "train" or stem.startswith(("train_", "train-")):
        return "train"
    if stem in ("val", "valid", "validation", "dev") or stem.startswith(
        ("val_", "val-", "valid", "validation", "dev_", "dev-")
    ):
        return "val"
    if stem == "test" or stem.startswith(("test_", "test-")):
        return "test"
    return None


def _is_data_file(name: str) -> bool:
    return name.lower().endswith(DATA_SUFFIXES)


def looks_like_hub_id(text: str) -> bool:
    return bool(re.fullmatch(r"[\w.-]+/[\w.-]+", text)) and not Path(text).exists()


def parse_split_files(items: Optional[List[str]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for item in items or []:
        if "=" not in item:
            raise LoadError(f"--split-files expects NAME=FILE, got {item!r}")
        name, path = item.split("=", 1)
        name = name.strip().lower()
        if name in ("validation", "valid", "dev"):
            name = "val"
        if not name or not path.strip():
            raise LoadError(f"--split-files expects NAME=FILE, got {item!r}")
        if name in out:
            raise LoadError(f"split {name!r} given twice in --split-files")
        out[name] = path.strip()
    return out


def _hub_download(repo_id: str, revision: Optional[str]) -> Tuple[Path, List[str], str]:
    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise LoadError(
            "reading a Hugging Face dataset id needs huggingface_hub: "
            "pip install 'yosr-data-check[hub]' (or pass downloaded local files)"
        ) from exc
    try:
        api = HfApi()
        files = sorted(api.list_repo_files(repo_id, repo_type="dataset", revision=revision))
        local = snapshot_download(
            repo_id,
            repo_type="dataset",
            revision=revision,
            allow_patterns=["*.jsonl", "*.ndjson", "*.json", "*.parquet", "*.md", "LICENSE*", "license*", "README*", "readme*"],
        )
    except Exception as exc:  # network / auth / missing repo
        raise LoadError(f"could not download dataset {repo_id!r} from the Hugging Face Hub: {type(exc).__name__}") from exc
    return Path(local), files, revision or "main"


def resolve_source(
    target: str,
    split_files: Optional[Dict[str, str]] = None,
    revision: Optional[str] = None,
) -> Source:
    split_files = split_files or {}
    path = Path(target).expanduser()
    if path.exists():
        if path.is_file():
            root = path.parent
            src = Source(kind="local", display=path.name, root=root)
            if split_files:
                for name, rel in split_files.items():
                    p = Path(rel).expanduser()
                    if not p.is_absolute():
                        p = root / p if not p.exists() else p
                    if not p.is_file():
                        raise LoadError(f"split file for {name!r} not found: {rel}")
                    src.files[name] = p
                    src.labels[name] = p.name
            else:
                name = split_name_for(path.name) or "data"
                src.files[name] = path
                src.labels[name] = path.name
            return src
        # folder
        root = path
        src = Source(kind="local", display=path.resolve().name or "dataset", root=root)
        if split_files:
            for name, rel in split_files.items():
                p = Path(rel).expanduser()
                if not p.is_absolute():
                    p = root / p
                if not p.is_file():
                    raise LoadError(f"split file for {name!r} not found: {rel}")
                src.files[name] = p
                src.labels[name] = p.name
            return src
        candidates: Dict[str, List[Path]] = {}
        for p in sorted(root.rglob("*")):
            if not p.is_file() or not _is_data_file(p.name):
                continue
            if any(part.startswith(".") for part in p.relative_to(root).parts):
                continue
            s = split_name_for(p.name)
            if s:
                candidates.setdefault(s, []).append(p)
        if not candidates:
            data = [p for p in sorted(root.iterdir()) if p.is_file() and _is_data_file(p.name)]
            if len(data) == 1:
                src.files["data"] = data[0]
                src.labels["data"] = data[0].name
                return src
            raise LoadError(
                "no train/val/test data files found in the folder; name them train.jsonl, val.jsonl, "
                "test.jsonl or pass --split-files"
            )
        for s, ps in candidates.items():
            if len(ps) > 1:
                names = ", ".join(p.name for p in ps)
                raise LoadError(f"several files look like the {s!r} split ({names}); pick one with --split-files")
            src.files[s] = ps[0]
            src.labels[s] = ps[0].name
        return src

    if looks_like_hub_id(target):
        local, repo_files, rev = _hub_download(target, revision)
        src = Source(
            kind="hub",
            display=target,
            root=local,
            repo_files=repo_files,
            repo_id=target,
            revision=rev,
        )
        if split_files:
            for name, rel in split_files.items():
                p = local / rel
                if not p.is_file():
                    raise LoadError(f"split file for {name!r} not found in {target}: {rel}")
                src.files[name] = p
                src.labels[name] = rel
            return src
        candidates = {}
        for rel in repo_files:
            if not _is_data_file(rel):
                continue
            s = split_name_for(rel)
            if s:
                candidates.setdefault(s, []).append(rel)
        if not candidates:
            data = [rel for rel in repo_files if _is_data_file(rel) and "/" not in rel]
            if len(data) == 1:
                src.files["data"] = local / data[0]
                src.labels["data"] = data[0]
                return src
            raise LoadError(f"no train/val/test data files found in {target}; pass --split-files")
        for s, rels in candidates.items():
            if len(rels) > 1:
                raise LoadError(
                    f"several files in {target} look like the {s!r} split ({', '.join(rels)}); "
                    "pick one with --split-files"
                )
            src.files[s] = local / rels[0]
            src.labels[s] = rels[0]
        return src

    raise LoadError(f"input not found: {target!r} is neither a local path nor a Hugging Face dataset id (org/name)")


def ordered_splits(names) -> List[str]:
    names = list(names)
    known = [s for s in SPLIT_ORDER if s in names]
    rest = sorted(n for n in names if n not in SPLIT_ORDER)
    return known + rest


def _read_jsonl(path: Path, split: SplitData) -> None:
    with open(path, "r", encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, start=1):
            if not line.strip():
                split.blank_lines += 1
                continue
            idx = len(split.rows)
            try:
                value = json.loads(line)
                split.rows.append(RawRow(idx, lineno, value))
            except json.JSONDecodeError as exc:
                split.rows.append(RawRow(idx, lineno, None, f"invalid JSON: {exc.msg} (column {exc.colno})"))


def _read_json(path: Path, split: SplitData) -> None:
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            value = json.load(fh)
    except json.JSONDecodeError as exc:
        split.rows.append(RawRow(0, exc.lineno, None, f"invalid JSON: {exc.msg} (column {exc.colno})"))
        return
    if isinstance(value, dict):
        for key in ("data", "rows", "examples"):
            if isinstance(value.get(key), list):
                value = value[key]
                break
        else:
            value = [value]
    if not isinstance(value, list):
        split.file_error = "JSON file is neither a list of rows nor an object with a 'data' list"
        return
    for i, row in enumerate(value):
        split.rows.append(RawRow(i, None, row))


def _read_parquet(path: Path, split: SplitData) -> None:
    try:
        import pyarrow.parquet as pq
    except ImportError:
        split.file_error = "reading Parquet needs pyarrow: pip install 'yosr-data-check[parquet]'"
        return
    table = pq.read_table(path)
    for i, row in enumerate(table.to_pylist()):
        split.rows.append(RawRow(i, None, row))


def read_split(name: str, path: Path, label: str) -> SplitData:
    split = SplitData(name=name, label=label)
    lower = path.name.lower()
    try:
        if lower.endswith((".jsonl", ".ndjson")):
            _read_jsonl(path, split)
        elif lower.endswith(".json"):
            _read_json(path, split)
        elif lower.endswith(".parquet"):
            _read_parquet(path, split)
        else:
            split.file_error = f"unsupported file type: {path.name} (use .jsonl, .json or .parquet)"
    except UnicodeDecodeError:
        split.file_error = f"{label} is not valid UTF-8"
    except OSError as exc:
        split.file_error = f"could not read {label}: {exc.strerror}"
    return split


def adjacent_docs(root: Path) -> Dict[str, Optional[str]]:
    """Return {'license': filename or None, 'readme': filename or None} for files in root."""
    found: Dict[str, Optional[str]] = {"license": None, "readme": None}
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return found
    for n in names:
        low = n.lower()
        if not (root / n).is_file():
            continue
        if found["license"] is None and (low == "license" or low.startswith(("license.", "license-", "licence", "copying"))):
            found["license"] = n
        if found["readme"] is None and (low == "readme" or low.startswith("readme.")):
            found["readme"] = n
    return found
