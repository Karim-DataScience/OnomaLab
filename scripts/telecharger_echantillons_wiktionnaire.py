"""Télécharge quelques pages du Wiktionnaire (wikitext brut) pour valider le parseur.

Usage : python scripts/telecharger_echantillons_wiktionnaire.py
Les fichiers vont dans data/raw/wiktionnaire_echantillons/ (ignoré par git).
"""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TITRES = [
    "Alexandre",
    "Yanis",
    "Marie",
    "Léa",
    "Gabriel",
    "Adam",
    "Clovis",
    "Ronan",
    "Sarah",
    "eau",
]
# "eau" n'est pas un prénom : il doit être ignoré par le parseur (témoin négatif).
SORTIE = Path("data/raw/wiktionnaire_echantillons")
UA = "OnomaLab/0.4 (https://github.com/Karim-DataScience/OnomaLab; validation de parseur)"


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    for titre in TITRES:
        url = f"https://fr.wiktionary.org/w/index.php?title={urllib.parse.quote(titre)}&action=raw"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                (SORTIE / f"{titre}.wikitext").write_bytes(r.read())
            print(f"ok   {titre}")
        except urllib.error.URLError as e:
            print(f"ECHEC {titre} : {e}")
        time.sleep(1)


if __name__ == "__main__":
    main()
