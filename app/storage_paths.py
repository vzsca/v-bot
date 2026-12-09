"""Resolve persistent runtime files outside the immutable application image."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def data_path(filename: str) -> Path:
    """Return a runtime data path, defaulting to the repository root for local use."""
    if (
        not isinstance(filename, str)
        or not filename
        or filename in {".", ".."}
        or "/" in filename
        or "\\" in filename
    ):
        raise ValueError("filename must be a plain file name")

    configured = os.getenv("VBOT_DATA_DIR", "").strip()
    base = Path(configured).expanduser() if configured else ROOT
    base.mkdir(parents=True, exist_ok=True)
    return base / filename
