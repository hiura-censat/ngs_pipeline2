from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_references(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8") as handle:
        document: Any = yaml.safe_load(handle)
    references = document.get("references") if isinstance(document, dict) else None
    if not isinstance(references, dict) or not references:
        raise ValueError(f"No references are defined in {path}")
    return references


def resolve_reference(references: dict[str, dict[str, str]], name: str) -> dict[str, str]:
    try:
        return references[name]
    except KeyError as exc:
        choices = ", ".join(sorted(references))
        raise ValueError(f"Unknown reference '{name}'. Available: {choices}") from exc
