"""Sortie console : forcer l'UTF-8 quand la sortie est redirigée (Windows : cp1252 par défaut)."""

from __future__ import annotations

import sys


def utf8_stdout() -> None:
    for flux in (sys.stdout, sys.stderr):
        reconfigurer = getattr(flux, "reconfigure", None)
        if reconfigurer is not None:
            reconfigurer(encoding="utf-8", errors="replace")
