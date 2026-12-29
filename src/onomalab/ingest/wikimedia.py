"""Sources de recoupement : Wikipédia en français et Wiktionary en anglais (texte brut de l'API).

python -m onomalab.ingest.wikimedia telecharger --source wikipedia-fr
python -m onomalab.ingest.wikimedia indexer --source wikipedia-fr --apercu
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from onomalab.console import utf8_stdout
from onomalab.ingest.insee import connecter
from onomalab.normalize import normalize_name
from onomalab.rag.extraits import Extrait, indexer_extraits
from onomalab.schema.pack import load_pack

SOURCES = {
    "wikipedia-fr": (
        "https://fr.wikipedia.org/w/api.php",
        "Wikipédia",
        "Contributeurs de Wikipédia",
    ),
    "wikipedia-en": (
        "https://en.wikipedia.org/w/api.php",
        "Wikipedia",
        "Wikipedia contributors",
    ),
    "wiktionary-en": (
        "https://en.wiktionary.org/w/api.php",
        "Wiktionary",
        "Wiktionary contributors",
    ),
}
AGENT = "OnomaLab/0.8 (https://github.com/Karim-DataScience/OnomaLab)"
INDICE_ORIGINE = re.compile(
    r"(?i)\b(origine|latin|grec|hébr|germani|arabe|breton|celt|vient|dérivé|issu|signifi)"
)
ORIGIN_HINT = re.compile(r"(?i)\b(origin|deriv|latin|greek|hebrew|german|arabic|celtic|irish|mean)")
_TITRE = re.compile(r"^(=+)\s*(.*?)\s*=+\s*$", re.M)


def sections(texte: str) -> list[tuple[int, str, str]]:
    """[(niveau, titre, corps)] ; l'introduction a le niveau 0."""
    m = _TITRE.split(texte)
    reste = [(len(m[i]), m[i + 1], m[i + 2].strip()) for i in range(1, len(m), 3)]
    return [(0, "", m[0].strip()), *reste]


def etymologie(source: str, texte: str) -> str:
    """Passage utile d'une page, ou chaîne vide si la page ne parle pas d'un prénom."""
    s = sections(texte)
    if source == "wikipedia-en":
        if "given name" not in s[0][2].lower():
            return ""
        utiles = [c for _, t, c in s if re.search("(?i)etymology|origin|meaning", t) and c]
        if utiles:
            return " ".join([s[0][2], *utiles])
        return s[0][2] if ORIGIN_HINT.search(s[0][2]) else ""  # « X is a given name. » ne dit rien
    if source == "wikipedia-fr":
        if "prénom" not in s[0][2].lower():
            return ""
        utiles = [c for _, t, c in s if re.search("(?i)étymologie|origine", t) and c]
        if utiles:
            return " ".join([s[0][2], *utiles])
        # sans section dédiée, l'introduction doit dire d'où vient le prénom
        return s[0][2] if INDICE_ORIGINE.search(s[0][2]) else ""
    langue, ety, trouves = "", "", []
    for niveau, titre, corps in s:
        if niveau == 2:
            langue, ety = titre, ""
        elif langue in ("French", "English"):
            if titre.startswith("Etymology"):
                ety = corps
            elif titre == "Proper noun" and "given name" in corps and ety:
                trouves.append(f"{langue}: {ety}")
    return " ".join(dict.fromkeys(trouves))


def page(source: str, titre: str) -> str:
    params = {
        "action": "query",
        "prop": "extracts",
        "explaintext": 1,
        "redirects": 1,
        "titles": titre,
        "format": "json",
        "formatversion": 2,
    }
    requete = Request(f"{SOURCES[source][0]}?{urlencode(params)}", headers={"User-Agent": AGENT})
    with urlopen(requete, timeout=30) as r:
        p = json.load(r)["query"]["pages"][0]
    # une redirection vers un autre nom ne compte pas
    base = p["title"].split(" (")[0]
    return (
        p.get("extract", "") if normalize_name(base) == normalize_name(titre.split(" (")[0]) else ""
    )


def telecharger(source: str, prenoms: list[str], dossier: Path, pause: float = 1.0) -> int:
    dossier.mkdir(parents=True, exist_ok=True)
    trouves = 0
    for p in prenoms:
        fichier = dossier / f"{p}.txt"
        if fichier.exists():
            continue
        titres = {
            "wikipedia-fr": [f"{p} (prénom)", p],
            "wikipedia-en": [f"{p} (given name)", f"{p} (name)", p],
        }.get(source, [p])
        texte = ""
        for titre in titres:
            texte = page(source, titre)
            time.sleep(pause)
            if etymologie(source, texte):
                break
        fichier.write_text(texte, encoding="utf-8")  # vide : page absente, pas redemandée
        trouves += bool(etymologie(source, texte))
        print(p, "OK" if etymologie(source, texte) else "rien")
    return trouves


def extraits_du_dossier(source: str, dossier: Path, annee: int) -> list[Extrait]:
    _, livre, auteur = SOURCES[source]
    resultat = []
    for f in sorted(dossier.glob("*.txt")):
        texte = re.sub(r"\s+", " ", etymologie(source, f.read_text(encoding="utf-8")))[:1200]
        if texte:
            resultat.append(
                Extrait(
                    extrait_id=f"{source}:{f.stem}#1",
                    source_id=source,
                    pack="francais",
                    prenom=f.stem,
                    texte=texte,
                    livre=livre,
                    auteur=auteur,
                    annee=annee,
                    page=f.stem,
                    licence="CC BY-SA 4.0",
                )
            )
    return resultat


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Sources Wikimedia de recoupement")
    p.add_argument("action", choices=["telecharger", "indexer"])
    p.add_argument("--source", required=True, choices=SOURCES)
    p.add_argument("--liste", type=Path, default=Path("data/processed/selection_francais.txt"))
    p.add_argument("--limite", type=int, default=0)
    p.add_argument("--apercu", action="store_true")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    dossier = Path("data/raw") / args.source
    if args.action == "telecharger":
        noms = [x.strip() for x in args.liste.read_text(encoding="utf-8-sig").split("\n")]
        noms = [x for x in noms if x]
        n = telecharger(args.source, noms[: args.limite or None], dossier)
        print(f"{n} nouvelles pages utiles dans {dossier}")
        return
    extraits = extraits_du_dossier(args.source, dossier, time.localtime().tm_year)
    if args.apercu:
        for e in extraits[:10]:
            print(f"\n[{e.extrait_id}] {e.texte}")
        print(f"\n{len(extraits)} extraits")
        return
    con = connecter(args.db)
    n = indexer_extraits(con, extraits, load_pack("packs/francais/pack.yaml"))
    print(f"{n} extraits indexés")
    con.close()


if __name__ == "__main__":
    main()
