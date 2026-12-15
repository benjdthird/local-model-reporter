"""Shared normalization, path, and HTTP caching utilities for collectors."""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
FRONTEND_PUBLIC_DIR = PROJECT_ROOT / "frontend" / "public"
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

_EFFORT_SUFFIX_RE = re.compile(
    r"(?:_(?:max|high|xhigh|medium|low)|"
    r"-(?:self-hosted|thinking|instruct|chat|fp8|bf16|nvfp4|preview|latest))$",
    re.IGNORECASE,
)

_PAREN_ANNOTATION_RE = re.compile(
    r"\((?:high|max|low|medium|xhigh|thinking|non-thinking|fireworks|together|modal|"
    r"nvfp4|fp8|bf16|[a-z]{3}\s+\d{4}|\d{4})\)",
    re.IGNORECASE,
)


def normalize_model_key(name: str | None) -> str:
    """Normalize a model identifier for cross-source entity matching while preserving sizes/versions."""
    if not name:
        return ""
    s = name.strip()
    if "/" in s:
        s = s.rsplit("/", 1)[-1]
    s = _PAREN_ANNOTATION_RE.sub("", s)
    s = re.sub(r"[-_ ]preview\b", "", s, flags=re.I)
    s = _EFFORT_SUFFIX_RE.sub("", s.strip())
    s = s.lower()
    s = re.sub(r"(\d)p(\d)", r"\1.\2", s)
    return re.sub(r"[^a-z0-9]", "", s)


def normalize_family_key(name: str | None) -> str:
    """Coarser key stripping trailing date stamps (e.g. 20260910, 0905) for parameter inheritance."""
    base = normalize_model_key(name)
    # Strip trailing 8-digit YYYYMMDD or 4-digit MMDD/YYMM snapshot tags
    base = re.sub(r"(?:20\d{6}|\d{4})$", "", base)
    return base


def ensure_data_dirs() -> None:
    """Create local data, snapshot, and cache directories if absent."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
