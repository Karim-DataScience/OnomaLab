"""Télécharge quelques pages du Wiktionnaire pour valider les parseurs.

Usage :
  python scripts/telecharger_echantillons_wiktionnaire.py --mode html
  python scripts/telecharger_echantillons_wiktionnaire.py --mode wikitext
  python scripts/telecharger_echantillons_wiktionnaire.py --liste <fichier>
(html = texte rendu, recommandé ; reprend où il s'est arrêté : les pages déjà là sont sautées)
Les fichiers vont dans data/raw/ (ignoré par git).
"""

from __future__ import annotations

import argparse
import json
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
# "eau" n'est pas un prénom : il doit être ignoré par les parseurs (témoin négatif).
UA = "OnomaLab/0.4 (https://github.com/Karim-DataScience/OnomaLab; validation de parseur)"


def _url(titre: str, mode: str) -> str:
    t = urllib.parse.quote(titre)
    if mode == "wikitext":
        return f"https://fr.wiktionary.org/w/index.php?title={t}&action=raw"
    return (
        "https://fr.wiktionary.org/w/api.php?action=parse&prop=text&format=json"
        f"&formatversion=2&redirects=1&page={t}"
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["html", "wikitext"], default="html")
    p.add_argument("--titres", nargs="*", default=None)
    p.add_argument("--liste", type=Path, help="fichier texte, un titre par ligne")
    p.add_argument("--limite", type=int, default=0, help="nombre maximum de pages (0 = toutes)")
    args = p.parse_args()
    if args.liste:
        titres = [
            t.strip() for t in args.liste.read_text(encoding="utf-8-sig").splitlines() if t.strip()
        ]
    else:
        titres = args.titres or TITRES
    if args.limite:
        titres = titres[: args.limite]
    sortie = Path("data/raw") / (
        "wiktionnaire_rendu" if args.mode == "html" else "wiktionnaire_echantillons"
    )
    sortie.mkdir(parents=True, exist_ok=True)
    for titre in titres:
        extension = "html" if args.mode == "html" else "wikitext"
        if (sortie / f"{titre}.{extension}").exists():
            print(f"déjà là {titre}")
            continue
        req = urllib.request.Request(_url(titre, args.mode), headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                contenu = r.read()
            if args.mode == "html":
                html = json.loads(contenu)["parse"]["text"]
                (sortie / f"{titre}.html").write_text(html, encoding="utf-8")
            else:
                (sortie / f"{titre}.wikitext").write_bytes(contenu)
            print(f"ok   {titre}")
        except (urllib.error.URLError, KeyError, json.JSONDecodeError) as e:
            print(f"ECHEC {titre} : {e}")
        time.sleep(1)


if __name__ == "__main__":
    main()
