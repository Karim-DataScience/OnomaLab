"""Normalisation des prénoms et résolution des alias.

Pivot entre sources et scripts : variantes (Yanis / Yannis), graphies (latin, tifinagh,
hébreu, persan) et lettres turques (İ, ı, ş, ğ).
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import yaml

_SPECIAL = str.maketrans({"ı": "i", "İ": "i", "ß": "ss", "œ": "oe", "æ": "ae", "ø": "o", "ł": "l"})


def normalize_name(name: str) -> str:
    """Forme canonique de comparaison : minuscules, sans diacritiques, lettres uniquement."""
    s = name.translate(_SPECIAL)
    s = unicodedata.normalize("NFKD", s).casefold()
    s = "".join(c for c in s if not unicodedata.category(c).startswith("M"))
    return "".join(c for c in s if c.isalpha())


class AliasTable:
    """prénom canonique <-> variantes et graphies."""

    def __init__(self, groups: dict[str, list[str]]):
        self._index: dict[str, str] = {}
        for canonical, variants in groups.items():
            for form in [canonical, *variants]:
                key = normalize_name(form)
                if not key:
                    continue
                known = self._index.get(key)
                if known is not None and known != canonical:
                    raise ValueError(
                        f"alias ambigu : {form!r} pointe vers {known!r} et {canonical!r}"
                    )
                self._index[key] = canonical

    @classmethod
    def from_yaml(cls, path: str | Path) -> AliasTable:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig")) or {}
        return cls({k: list(v or []) for k, v in data.items()})

    def resolve(self, name: str) -> str | None:
        return self._index.get(normalize_name(name))
