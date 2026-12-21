"""Liste les prénoms français du Wiktionnaire (catégories par genre) via l'API.

Usage : python scripts/lister_prenoms_wiktionnaire.py
Écrit data/raw/wiktionnaire_titres.json : [{"titre", "genre", "categorie"}, ...]
- les trois catégories par genre donnent le genre ;
- les autres sous-catégories de « Prénoms en français » (arabes, anglais, grecs…) donnent la
  catégorie d'origine, sans genre.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

CATEGORIES = {
    "Catégorie:Prénoms masculins en français": "M",
    "Catégorie:Prénoms féminins en français": "F",
    "Catégorie:Prénoms mixtes en français": "Mixte",
}
UA = "OnomaLab/0.4 (https://github.com/Karim-DataScience/OnomaLab; liste de prénoms)"
SORTIE = Path("data/raw/wiktionnaire_titres.json")


PARENT = "Catégorie:Prénoms en français"


def _page(categorie: str, suite: str | None, type_membre: str = "page") -> dict:
    params = {
        "action": "query",
        "list": "categorymembers",
        "cmtitle": categorie,
        "cmlimit": "500",
        "cmtype": type_membre,
        "format": "json",
        "formatversion": "2",
    }
    if suite:
        params["cmcontinue"] = suite
    url = "https://fr.wiktionary.org/w/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def _membres(categorie: str, type_membre: str) -> list[str]:
    titres: list[str] = []
    suite = None
    while True:
        data = _page(categorie, suite, type_membre)
        titres.extend(m["title"] for m in data["query"]["categorymembers"])
        suite = data.get("continue", {}).get("cmcontinue")
        if not suite:
            return titres
        time.sleep(1)


def main() -> None:
    resultat: list[dict] = []
    sous_categories = [c for c in _membres(PARENT, "subcat") if c not in CATEGORIES]
    time.sleep(1)
    print(f"{len(sous_categories)} autres sous-catégories dans « Prénoms en français »")
    for categorie in sous_categories:
        pages = _membres(categorie, "page")
        nom = categorie.split(":", 1)[-1]
        resultat.extend({"titre": t, "genre": None, "categorie": nom} for t in pages)
        print(f"{categorie} : {len(pages)} titres")
        time.sleep(1)
    for categorie, genre in CATEGORIES.items():
        suite = None
        n = 0
        while True:
            data = _page(categorie, suite)
            membres = data["query"]["categorymembers"]
            resultat.extend({"titre": m["title"], "genre": genre} for m in membres)
            n += len(membres)
            suite = data.get("continue", {}).get("cmcontinue")
            if not suite:
                break
            time.sleep(1)
        print(f"{categorie} : {n} titres")
        time.sleep(1)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(resultat)} titres écrits dans {SORTIE}")


if __name__ == "__main__":
    main()
