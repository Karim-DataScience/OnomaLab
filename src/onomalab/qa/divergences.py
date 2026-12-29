"""Repère les prénoms dont les sources ne donnent pas la même langue d'origine.

`python -m onomalab.qa.divergences --lot data/processed/lot/gemma-v3`
C'est un signal de relecture, pas un verdict : seules les langues citées sont comparées,
pas les significations.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import duckdb

from onomalab.console import utf8_stdout

LANGUES = {
    "hébreu": r"h[ée]bre|h[ée]bra|hebrew",
    "germanique": r"germani|francique|frankish|haut allemand|high german|gothi",
    "arabe": r"arabe|arabic",
    "celtique": r"celt|breton|gaulois|gaelic|ga[ée]li|irish|welsh",
    "scandinave": r"scandinav|norse|nordique",
    "persan": r"persan|perse|persian",
    "grec": r"\bgrec|\bgreek",
    "latin": r"\blatin|\broman\b",
}
VEHICULES = {"grec", "latin"}  # transmettent souvent un nom né ailleurs


def langues(texte: str) -> set[str]:
    trouvees = {nom for nom, motif in LANGUES.items() if re.search(motif, texte, re.I)}
    return trouvees - VEHICULES or trouvees


# Hanks liste les formes d'autres langues (« Cognates: Irish … ») : ce n'est pas l'origine
RENVOIS = re.compile(
    r"(?i)\b(cognates?|variants?|short forms?|pet forms?|feminine forms?)\b.*", re.S
)


def par_source(extraits: list[tuple[str, str]]) -> dict[str, set[str]]:
    resultat: dict[str, set[str]] = {}
    for extrait_id, texte in extraits:
        source = extrait_id.split(":")[0]
        if source == "prive-hanks":
            texte = RENVOIS.sub("", texte)
        resultat.setdefault(source, set()).update(langues(texte))
    return {s: v for s, v in resultat.items() if v}


def divergent(sources: dict[str, set[str]]) -> bool:
    """Vrai si deux sources nomment des langues d'origine sans aucune en commun.

    Une source qui ne cite que le latin ou le grec (voie de transmission) n'en contredit aucune.
    """
    ensembles = [v for v in sources.values() if v - VEHICULES]
    return any(not (a & b) for i, a in enumerate(ensembles) for b in ensembles[i + 1 :])


def resume(sources: dict[str, set[str]]) -> str:
    return " ; ".join(f"{s} : {', '.join(sorted(v))}" for s, v in sorted(sources.items()))


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Origines divergentes entre sources")
    p.add_argument("--lot", type=Path, required=True)
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    texte = (args.lot / "fiches.jsonl").read_text(encoding="utf-8")
    prenoms = [json.loads(x)["fiche"]["prenom"] for x in texte.split("\n") if x.strip()]
    lignes = []
    with duckdb.connect(str(args.db), read_only=True) as con:
        for prenom in prenoms:
            s = par_source(
                con.execute(
                    "SELECT extrait_id, texte FROM extraits WHERE prenom = ?", [prenom]
                ).fetchall()
            )
            if divergent(s):
                lignes.append((prenom, resume(s)))
    sortie = args.lot / "divergences.csv"
    with sortie.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["prenom", "langues_par_source"])
        w.writerows(lignes)
    print(f"{len(lignes)} prénoms sur {len(prenoms)} à origine divergente : {sortie}")


if __name__ == "__main__":
    main()
