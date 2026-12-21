"""Sélection des prénoms à indexer : titres du Wiktionnaire croisés avec la popularité INSEE.

Le fichier INSEE n'a pas d'accents (« HELENE ») et le Wiktionnaire en a (« Hélène »). Le croisement
se fait donc sur la forme normalisée, et les titres qui se normalisent pareil (André / Andre,
Louis / Louïs) forment UN groupe : leurs naissances ne sont comptées qu'une fois.
Deux listes utiles :
- les groupes classés par naissances (ce qu'on va télécharger et indexer) ;
- les prénoms très donnés en France sans page dans les catégories listées (à chercher autrement).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb

from onomalab.console import utf8_stdout
from onomalab.ingest.insee import connecter
from onomalab.normalize import normalize_name


def lire_titres(chemin: str | Path) -> list[dict]:
    """Liste [{"titre", "genre", "categorie"}] écrite par scripts/lister_prenoms_wiktionnaire.py."""
    donnees = json.loads(Path(chemin).read_text(encoding="utf-8-sig"))
    if not isinstance(donnees, list) or any("titre" not in d for d in donnees):
        raise ValueError(f"{Path(chemin).name} : liste de {{'titre': ..., 'genre': ...}} attendue")
    fusion: dict[str, dict] = {}
    for d in donnees:
        titre, genre = d["titre"], d.get("genre")
        courant = fusion.get(titre)
        if courant is None:
            fusion[titre] = {"titre": titre, "genre": genre, "categorie": d.get("categorie")}
            continue
        if genre and courant["genre"] and genre != courant["genre"]:
            courant["genre"] = "Mixte"
        courant["genre"] = courant["genre"] or genre
        courant["categorie"] = courant["categorie"] or d.get("categorie")
    return list(fusion.values())


def _charger_titres(con: duckdb.DuckDBPyConnection, titres: list[dict]) -> None:
    con.execute("DROP TABLE IF EXISTS _titres")
    con.execute("CREATE TEMP TABLE _titres (titre VARCHAR, norm VARCHAR, genre VARCHAR)")
    con.executemany(
        "INSERT INTO _titres VALUES (?, ?, ?)",
        [(t["titre"], normalize_name(t["titre"]), t.get("genre")) for t in titres],
    )


def classer_par_popularite(
    con: duckdb.DuckDBPyConnection,
    titres: list[dict],
    min_naissances: int = 0,
    depuis: int | None = None,
) -> list[dict]:
    """Groupes de titres classés par naissances (effectifs arrondis par l'INSEE).

    `depuis` : ne compter que les naissances de cette année et après (prénoms d'aujourd'hui).
    Chaque groupe : {"titres": [...], "genre", "naissances"}.
    """
    _charger_titres(con, titres)
    filtre, params = ("AND n.annee >= ?", [depuis]) if depuis else ("", [])
    lignes = con.execute(
        f"""
        SELECT t.norm, list(DISTINCT t.titre ORDER BY t.titre), list(DISTINCT t.genre),
               coalesce((SELECT sum(n.nombre) FROM naissances n
                         WHERE n.prenom_norm = t.norm {filtre}), 0) AS total
        FROM _titres t
        GROUP BY t.norm
        ORDER BY total DESC, t.norm
        """,
        params,
    ).fetchall()
    groupes = []
    for _, noms, genres, total in lignes:
        genres = sorted(g for g in genres if g)
        genre = genres[0] if len(genres) == 1 else ("Mixte" if genres else None)
        if total >= min_naissances:
            groupes.append({"titres": noms, "genre": genre, "naissances": int(total)})
    return groupes


def manquants_wiktionnaire(
    con: duckdb.DuckDBPyConnection,
    titres: list[dict],
    top: int = 200,
    depuis: int | None = None,
) -> list[dict]:
    """Prénoms les plus donnés en France sans titre correspondant dans la liste."""
    _charger_titres(con, titres)
    filtre, params = ("AND annee >= ?", [depuis]) if depuis else ("", [])
    lignes = con.execute(
        f"""
        SELECT min(prenom) AS prenom, sum(nombre) AS total
        FROM naissances
        WHERE prenom_norm NOT IN (SELECT norm FROM _titres) {filtre}
        GROUP BY prenom_norm
        ORDER BY total DESC
        LIMIT ?
        """,
        [*params, top],
    ).fetchall()
    return [{"prenom": p, "naissances": int(n)} for p, n in lignes]


def titre_depuis_insee(prenom: str) -> str:
    """JEAN-PIERRE -> Jean-Pierre (sans accents : la page peut ne pas exister)."""
    return prenom.title()


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Sélectionne les prénoms Wiktionnaire par popularité")
    p.add_argument("--titres", required=True, type=Path)
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    p.add_argument("--top", type=int, default=500, help="nombre de groupes de prénoms")
    p.add_argument("--min", type=int, default=1, dest="minimum", help="naissances minimum")
    p.add_argument(
        "--depuis", type=int, default=None, help="naissances depuis cette année (ex. 2000)"
    )
    p.add_argument(
        "--avec-manquants", type=int, default=0, help="ajoute les N prénoms très donnés sans titre"
    )
    p.add_argument("--sortie", type=Path, default=Path("data/processed/selection_francais.txt"))
    args = p.parse_args(argv)

    titres = lire_titres(args.titres)
    con = connecter(args.db)
    groupes = classer_par_popularite(con, titres, args.minimum, args.depuis)
    choisis = groupes[: args.top]
    manquants = manquants_wiktionnaire(con, titres, max(args.avec_manquants, 15), args.depuis)
    a_tester = [titre_depuis_insee(m["prenom"]) for m in manquants[: args.avec_manquants]]

    lignes = [t for g in choisis for t in g["titres"]] + a_tester
    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8")

    periode = f"depuis {args.depuis}" if args.depuis else "1900-2025"
    multi = [g for g in groupes if len(g["titres"]) > 1]
    print(f"Titres : {len(titres)} | groupes de prénoms : {len(groupes)} (naissances {periode})")
    print(f"Groupes ayant plusieurs graphies dans le Wiktionnaire : {len(multi)}")
    print(
        f"Sélection : {len(choisis)} groupes, {len(lignes)} titres à télécharger -> {args.sortie}"
    )
    if a_tester:
        print(f"dont {len(a_tester)} titres déduits de l'INSEE (la page peut ne pas exister)")
    print("\nTop 15 :")
    for g in choisis[:15]:
        print(f"  {' / '.join(g['titres']):<22} {g['genre'] or '?':<6} {g['naissances']:>9}")
    print("\nTrès donnés en France mais sans titre dans les catégories listées (top 15) :")
    for m in manquants[:15]:
        print(f"  {m['prenom']:<15} {m['naissances']:>9}")
    con.close()
