"""Jeu « Super Prénom » (data.gouv.fr, Licence Ouverte 2.0) : origine et sens par prénom.

Source d'appoint : elle ne cite pas ses propres références et ne compte pas dans le minimum
de sources. `prenoms-fete.csv` reprend les mêmes données : inutile de l'indexer en plus.
  python -m onomalab.ingest.superprenom data/raw/prenoms-origines.csv --apercu
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

from onomalab.console import utf8_stdout
from onomalab.ingest.insee import connecter
from onomalab.normalize import normalize_name
from onomalab.rag.extraits import Extrait, indexer_extraits
from onomalab.schema.pack import load_pack


def extraire(chemin: Path, noms: list[str], annee: int) -> list[Extrait]:
    with chemin.open(encoding="utf-8-sig", newline="") as f:
        lignes = {normalize_name(r["prenom"]): r for r in csv.DictReader(f)}
    resultat = []
    for nom in noms:
        r = lignes.get(normalize_name(nom))
        if r and r["origine"] and r["signification"]:
            resultat.append(
                Extrait(
                    extrait_id=f"superprenom:{nom}#1",
                    source_id="superprenom",
                    pack="francais",
                    prenom=nom,
                    texte=f"Origine : {r['origine']}. Signification : « {r['signification']} ».",
                    livre="Super Prénom (data.gouv.fr)",
                    auteur="Super Prénom",
                    annee=annee,
                    page=r["prenom"],
                    licence="Licence Ouverte 2.0",
                )
            )
    return resultat


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Origines et sens du jeu Super Prénom")
    p.add_argument("csv", type=Path)
    p.add_argument("--liste", type=Path, default=Path("data/processed/selection_francais.txt"))
    p.add_argument("--apercu", action="store_true")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    lignes = args.liste.read_text(encoding="utf-8-sig").split("\n")
    noms = [x.strip() for x in lignes if x.strip()]
    extraits = extraire(args.csv, noms, time.localtime().tm_year)
    if args.apercu:
        for e in extraits[:10]:
            print(f"[{e.extrait_id}] {e.texte}")
        print(f"\n{len(extraits)} extraits pour {len(noms)} prénoms")
        return
    con = connecter(args.db)
    n = indexer_extraits(con, extraits, load_pack("packs/francais/pack.yaml"))
    print(f"{n} extraits indexés")
    con.close()


if __name__ == "__main__":
    main()
