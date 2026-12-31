"""License and dataset-card checks for local folders and Hugging Face datasets."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Optional

from .loading import Source, adjacent_docs


def _front_matter_license(readme: Path) -> Optional[str]:
    try:
        text = readme.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return None
    lm = re.search(r"^license:\s*(.+?)\s*$", m.group(1), re.MULTILINE)
    if not lm:
        return None
    return lm.group(1).strip().strip("'\"") or None


def _hub_card(repo_id: str, revision: Optional[str]) -> Dict[str, Any]:
    try:
        from huggingface_hub import HfApi
    except ImportError:
        return {"error": "huggingface_hub not installed"}
    try:
        info = HfApi().dataset_info(repo_id, revision=revision)
    except Exception as exc:
        return {"error": type(exc).__name__}
    card = info.card_data.to_dict() if info.card_data is not None else {}
    lic = card.get("license")
    if isinstance(lic, list):
        lic = ", ".join(str(x) for x in lic)
    return {"license": lic, "gated": bool(getattr(info, "gated", False))}


def check_metadata(src: Source) -> Dict[str, Any]:
    docs = adjacent_docs(src.root)
    result: Dict[str, Any] = {
        "license": None,
        "license_source": None,
        "license_file": docs["license"],
        "readme": docs["readme"],
    }
    if src.kind == "hub" and src.repo_id:
        card = _hub_card(src.repo_id, src.revision)
        names = {Path(f).name.lower() for f in src.repo_files if "/" not in f}
        result["readme"] = "README.md" if "readme.md" in names else None
        result["license_file"] = next((f for f in sorted(src.repo_files) if "/" not in f and f.lower().startswith(("license", "licence"))), None)
        if card.get("error"):
            result["card_error"] = card["error"]
        if card.get("license"):
            result["license"] = card["license"]
            result["license_source"] = "dataset card metadata"
    if result["license"] is None and result["readme"]:
        lic = _front_matter_license(src.root / result["readme"])
        if lic:
            result["license"] = lic
            result["license_source"] = f"{result['readme']} front matter"
    if result["license"] is None and result["license_file"]:
        result["license_source"] = f"{result['license_file']} file present (license name not parsed)"
    return result
