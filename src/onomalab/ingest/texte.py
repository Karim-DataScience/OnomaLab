"""Livre en texte brut (Project Gutenberg) : les phrases sur l’origine d’un prénom.

  python -m onomalab.ingest.texte data/raw/yonge.txt --id yonge-1884 --titre "History of Christian
  Names" --auteur "Charlotte M. Yonge" --annee 1884 --apercu
Une phrase retenue cite le prénom ET un indice d'étymologie. Elle peut pourtant parler d'un
autre nom : contrôler l'aperçu.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from onomalab.console import utf8_stdout
from onomalab.ingest.insee import connecter
from onomalab.rag.extraits import Extrait, indexer_extraits
from onomalab.schema.pack import load_pack

INDICE = re.compile(
    r"(?i)\b(mean(?:s|ing)?|signif\w+|derived|comes from|Hebrew|Greek|Latin|Teutonic|German|"
    r"Keltic|Celtic|Arabic|Persian|Norse)\b"
)


def phrases_par_nom(texte: str, noms: list[str], maximum: int = 3) -> dict[str, str]:
    texte = re.sub(r"\*\*\* (START|END) OF.*", "", texte)
    phrases = [
        " ".join(p.split())
        for bloc in re.split(r"\n\s*\n", texte)
        if not re.search("[│┌└├]", bloc)  # tableaux de formes, sans étymologie
        for p in re.split(r"(?<=[.!?])\s+(?=[A-Z])", bloc)
    ]
    phrases = [p for p in phrases if 40 <= len(p) <= 600 and INDICE.search(p)]
    resultat = {}
    for nom in noms:
        motif = re.compile(rf"(?<![\w-]){re.escape(nom)}(?![\w-])")
        # le nom doit ouvrir la phrase et l'indice le suivre de près, sinon elle parle d'autre chose
        trouvees = [
            p
            for p in phrases
            if (m := motif.search(p))
            and m.start() <= 60
            and INDICE.search(p[m.end() : m.end() + 90])
        ]
        if trouvees:
            resultat[nom] = " […] ".join(trouvees[:maximum])[:1200]
    return resultat


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Phrases d'étymologie d'un livre en texte brut")
    p.add_argument("fichier", type=Path)
    p.add_argument("--id", required=True)
    p.add_argument("--titre", required=True)
    p.add_argument("--auteur", required=True)
    p.add_argument("--annee", type=int, required=True)
    p.add_argument("--liste", type=Path, default=Path("data/processed/selection_francais.txt"))
    p.add_argument("--apercu", action="store_true")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    lignes = args.liste.read_text(encoding="utf-8-sig").split("\n")
    noms = [x.strip() for x in lignes if x.strip()]
    trouves = phrases_par_nom(args.fichier.read_text(encoding="utf-8-sig"), noms)
    extraits = [
        Extrait(
            extrait_id=f"{args.id}:{nom}#1",
            source_id=args.id,
            pack="francais",
            prenom=nom,
            texte=texte,
            livre=args.titre,
            auteur=args.auteur,
            annee=args.annee,
            page=nom,
            licence="domaine public",
        )
        for nom, texte in trouves.items()
    ]
    if args.apercu:
        for e in extraits[:15]:
            print(f"\n[{e.extrait_id}] {e.texte[:300]}")
        print(f"\n{len(extraits)} prénoms")
        return
    con = connecter(args.db)
    n = indexer_extraits(con, extraits, load_pack("packs/francais/pack.yaml"))
    print(f"{n} extraits indexés")
    con.close()


if __name__ == "__main__":
    main()
