"""Import d'exports Wikidata (JSON « simple » du service de requêtes) dans DuckDB.

Deux sortes de liens à ne PAS confondre :
- variantes d'écriture d'un même prénom (Yanis / Yannis) : servent à additionner la popularité ;
- équivalents d'une autre langue (Alexandre / Alejandro / Alexander) : servent au contenu
  « le même prénom dans le monde », jamais à additionner des chiffres.
Les liens P460 de Wikidata (« said to be the same as ») sont des équivalents, pas des variantes.
Les données sont à relire : elles contiennent des formes dérivées et quelques liens douteux.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import duckdb

from onomalab.console import utf8_stdout
from onomalab.normalize import normalize_name

GENRES = {
    "prénom masculin": "M",
    "male given name": "M",
    "prénom féminin": "F",
    "female given name": "F",
    "prénom mixte": "Mixte",
    "prénom unisexe": "Mixte",
    "unisex given name": "Mixte",
}
RELATIONS = {
    "même nom que": "equivalent",
    "même nom que (inverse)": "equivalent",
    "version autre genre": "autre_genre",
}
_QID = re.compile(r"^Q\d+$")


def _lire(chemin: str | Path | list[str | Path]) -> list[dict]:
    """Lit un ou plusieurs exports (liste de lignes) et les concatène."""
    chemins = chemin if isinstance(chemin, list) else [chemin]
    lignes: list[dict] = []
    for c in chemins:
        donnees = json.loads(Path(c).read_text(encoding="utf-8-sig"))
        if not isinstance(donnees, list):
            raise ValueError(
                f"{Path(c).name} : liste attendue (export « JSON fichier » du service de requêtes)"
            )
        lignes.extend(donnees)
    return lignes


def charger_prenoms_wikidata(
    con: duckdb.DuckDBPyConnection, chemin: str | Path | list[str | Path]
) -> dict[str, int]:
    """Table `wd_prenoms` : un prénom Wikidata (QID), son genre, ses langues et écritures."""
    lignes = _lire(chemin)
    par_qid: dict[str, dict] = {}
    for r in lignes:
        if "item" not in r or "itemLabel" not in r:
            raise ValueError(
                "colonnes attendues : item, itemLabel (typeLabel, langLabel, scriptLabel)"
            )
        qid = r["item"].rsplit("/", 1)[-1]
        p = par_qid.setdefault(
            qid, {"label": r["itemLabel"], "genre": None, "langues": set(), "ecritures": set()}
        )
        p["genre"] = p["genre"] or GENRES.get(r.get("typeLabel", "").lower())
        if r.get("langLabel"):
            p["langues"].add(r["langLabel"])
        if r.get("scriptLabel"):
            p["ecritures"].add(r["scriptLabel"])
    con.execute("DROP TABLE IF EXISTS wd_prenoms")
    con.execute(
        "CREATE TABLE wd_prenoms (qid VARCHAR PRIMARY KEY, label VARCHAR, label_norm VARCHAR, "
        "genre VARCHAR, langues VARCHAR[], ecritures VARCHAR[])"
    )
    con.executemany(
        "INSERT INTO wd_prenoms VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                qid,
                p["label"],
                normalize_name(p["label"]),
                p["genre"],
                sorted(p["langues"]),
                sorted(p["ecritures"]),
            )
            for qid, p in par_qid.items()
        ],
    )
    return {"lignes": len(lignes), "prenoms": len(par_qid)}


def charger_relations_wikidata(
    con: duckdb.DuckDBPyConnection, chemin: str | Path | list[str | Path]
) -> dict[str, int]:
    """Table `wd_relations` : (prénom, autre forme, relation).

    `relation` vaut `equivalent` ou `autre_genre`.

    Écartés : relations inconnues, formes sans libellé (simple QID), liens vers soi-même,
    doublons (les liens Wikidata sont donnés dans les deux sens).
    """
    lignes = _lire(chemin)
    gardees: dict[tuple[str, str, str], tuple[str, str]] = {}
    ecartees = {"relation_inconnue": 0, "sans_libelle": 0, "meme_nom": 0}
    for r in lignes:
        relation = RELATIONS.get(r.get("relation", ""))
        if relation is None:
            ecartees["relation_inconnue"] += 1
            continue
        prenom, autre = r.get("itemLabel", "").strip(), r.get("otherLabel", "").strip()
        if not prenom or not autre or _QID.match(autre):
            ecartees["sans_libelle"] += 1
            continue
        if normalize_name(prenom) == normalize_name(autre):
            ecartees["meme_nom"] += 1
            continue
        gardees.setdefault((normalize_name(prenom), autre, relation), (prenom, autre))
    con.execute("DROP TABLE IF EXISTS wd_relations")
    con.execute(
        "CREATE TABLE wd_relations (prenom VARCHAR, prenom_norm VARCHAR, autre VARCHAR, "
        "autre_norm VARCHAR, relation VARCHAR)"
    )
    con.executemany(
        "INSERT INTO wd_relations VALUES (?, ?, ?, ?, ?)",
        [
            (prenom, cle[0], autre, normalize_name(autre), cle[2])
            for cle, (prenom, autre) in gardees.items()
        ],
    )
    return {"lignes": len(lignes), "relations": len(gardees), **ecartees}


def charger_libelles_wikidata(
    con: duckdb.DuckDBPyConnection, chemin: str | Path | list[str | Path]
) -> dict[str, int]:
    """Table `wd_libelles` : libellés d'un élément dans d'autres langues (he, ar, fa…).

    Constat sur des exports réels : les libellés `kab` et `tr` sont souvent une simple copie du
    libellé français (« Alexandre »). Ils sont marqués `copie` et ne sont jamais des graphies.
    """
    lignes = _lire(chemin)
    uniques: dict[tuple[str, str, str], tuple[str, str, bool]] = {}
    for r in lignes:
        for cle in ("item", "itemLabel", "lang", "label"):
            if cle not in r:
                raise ValueError("colonnes attendues : item, itemLabel, lang, label")
        qid = r["item"].rsplit("/", 1)[-1]
        copie = r["label"].strip() == r["itemLabel"].strip()
        uniques.setdefault((qid, r["lang"], r["label"]), (r["itemLabel"], r["label"], copie))
    con.execute("DROP TABLE IF EXISTS wd_libelles")
    con.execute(
        "CREATE TABLE wd_libelles (qid VARCHAR, prenom VARCHAR, prenom_norm VARCHAR, "
        "langue VARCHAR, libelle VARCHAR, copie BOOLEAN)"
    )
    con.executemany(
        "INSERT INTO wd_libelles VALUES (?, ?, ?, ?, ?, ?)",
        [
            (qid, prenom, normalize_name(prenom), langue, libelle, copie)
            for (qid, langue, _), (prenom, libelle, copie) in uniques.items()
        ],
    )
    return {"lignes": len(lignes), "libelles": len(uniques)}


def chercher_prenoms(con: duckdb.DuckDBPyConnection, prenom: str) -> list[dict]:
    """Éléments Wikidata dont le libellé normalisé correspond (Yanis retrouve « Yánis »)."""
    lignes = con.execute(
        "SELECT qid, label, genre, langues, ecritures FROM wd_prenoms "
        "WHERE label_norm = ? ORDER BY qid",
        [normalize_name(prenom)],
    ).fetchall()
    return [
        {"qid": q, "label": lb, "genre": g, "langues": lg, "ecritures": e}
        for q, lb, g, lg, e in lignes
    ]


def graphies(
    con: duckdb.DuckDBPyConnection, prenom: str, langues: tuple[str, ...] = ("he", "ar", "fa")
) -> list[tuple[str, str]]:
    """[(langue, libellé)] hors copies du libellé français. Candidats à relire, pas des faits."""
    marques = ",".join("?" * len(langues))
    lignes = con.execute(
        f"SELECT DISTINCT langue, libelle FROM wd_libelles "
        f"WHERE prenom_norm = ? AND NOT copie AND langue IN ({marques}) ORDER BY langue, libelle",
        [normalize_name(prenom), *langues],
    ).fetchall()
    return [(lg, lb) for lg, lb in lignes]


def equivalents(
    con: duckdb.DuckDBPyConnection, prenom: str, relation: str = "equivalent"
) -> list[str]:
    """Formes liées à un prénom (équivalents d'autres langues, ou versions de l'autre genre)."""
    lignes = con.execute(
        "SELECT DISTINCT autre FROM wd_relations "
        "WHERE prenom_norm = ? AND relation = ? ORDER BY autre",
        [normalize_name(prenom), relation],
    ).fetchall()
    return [x[0] for x in lignes]


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Importe des exports Wikidata (JSON) dans DuckDB")
    p.add_argument(
        "--prenoms", type=Path, nargs="+", help="export(s) : item, itemLabel, typeLabel, langLabel…"
    )
    p.add_argument(
        "--libelles", type=Path, nargs="+", help="export(s) : item, itemLabel, lang, label"
    )
    p.add_argument("--relations", type=Path, help="export : itemLabel, relation, otherLabel")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    if not (args.prenoms or args.relations or args.libelles):
        p.error("donner --prenoms, --relations et/ou --libelles")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(args.db))
    if args.prenoms:
        print("Prénoms :", charger_prenoms_wikidata(con, args.prenoms))
    if args.relations:
        print("Relations :", charger_relations_wikidata(con, args.relations))
    if args.libelles:
        print("Libellés :", charger_libelles_wikidata(con, args.libelles))
    con.close()
