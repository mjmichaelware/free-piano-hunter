"""Lookup table of common digital piano and keyboard models."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources


@dataclass(frozen=True)
class ModelSpec:
    brand: str
    model: str
    keys: int
    action: str
    weighted: bool
    hammer: bool
    qualifies: bool
    aliases: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"{self.brand} {self.model}"


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


@lru_cache(maxsize=1)
def load_catalog() -> tuple[ModelSpec, ...]:
    raw = resources.files("free_piano_hunter.data").joinpath("models.json").read_text(encoding="utf-8")
    payload = json.loads(raw)
    specs = []
    for row in payload.get("models", []):
        aliases = tuple(row.get("aliases") or [])
        specs.append(
            ModelSpec(
                brand=row["brand"],
                model=row["model"],
                keys=int(row["keys"]),
                action=row["action"],
                weighted=bool(row["weighted"]),
                hammer=bool(row["hammer"]),
                qualifies=bool(row["qualifies"]),
                aliases=aliases,
            )
        )
    # Longer aliases first so "recital pro" wins over "recital".
    specs.sort(key=lambda spec: max((len(_normalize(a)) for a in spec.aliases), default=0), reverse=True)
    return tuple(specs)


def find_model(text: str) -> ModelSpec | None:
    haystack = _normalize(text)
    if not haystack:
        return None
    lowered = text.lower()
    for spec in load_catalog():
        candidates = list(spec.aliases) + [spec.model, f"{spec.brand} {spec.model}"]
        for alias in candidates:
            compact = _normalize(alias)
            if len(compact) < 3:
                continue
            if compact in haystack:
                return spec
            if re.search(rf"\b{re.escape(alias.lower())}\b", lowered):
                return spec
    return None
