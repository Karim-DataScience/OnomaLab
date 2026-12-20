"""Ingestion du Fichier des prénoms de l'INSEE dans DuckDB.

Format attendu (fichier national, CSV) : sexe, preusuel, annais, nombre.
- sexe : 1 = masculin, 2 = féminin
- les prénoms rares sont regroupés sous la valeur `_PRENOMS_RARES` (écartés ici)
- l'année `XXXX` regroupe les effectifs de prénoms trop peu fréquents (écartée ici)
- les effectifs sont arrondis : ce sont des ordres de grandeur, pas des comptes exacts
- les accents sont absents du fichier (« Rareș » devient « RARES ») : on compare donc sur la
  forme normalisée (`prenom_norm`).

Le fichier est à télécharger à la main depuis le site de l'INSEE (voir DATA_LICENSES.md).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from onomalab.normalize import normalize_name
from onomalab.schema.fiche import Popularite

COLONNES_REQUISES = {"sexe", "preusuel", "annais", "nombre"}


def connecter(chemin: str | Path = ":memory:") -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(chemin))


def _lecture_csv(csv_path: Path) -> str:
    chemin = str(csv_path).replace("\\", "/").replace("'", "''")
    return f"read_csv('{chemin}', all_varchar=true, header=true, normalize_names=true)"


def charger_insee(con: duckdb.DuckDBPyConnection, csv_path: str | Path) -> dict[str, int]:
    """(Re)crée la table `naissances` et retourne des statistiques de chargement."""
    csv_path = Path(csv_path)
    if not csv_path.is_file():
        raise FileNotFoundError(csv_path)
    source = _lecture_csv(csv_path)

    colonnes = {d[0] for d in con.execute(f"SELECT * FROM {source} LIMIT 0").description}
    manquantes = COLONNES_REQUISES - colonnes
    if manquantes:
        raise ValueError(
            f"colonnes manquantes dans {csv_path.name} : {sorted(manquantes)} "
            f"(trouvées : {sorted(colonnes)})"
        )

    con.execute("DROP TABLE IF EXISTS naissances")
    con.execute("DROP TABLE IF EXISTS _normalisation")
    con.execute("CREATE TEMP TABLE _normalisation (prenom VARCHAR, prenom_norm VARCHAR)")
    noms = con.execute(f"SELECT DISTINCT trim(preusuel) FROM {source}").fetchall()
    con.executemany(
        "INSERT INTO _normalisation VALUES (?, ?)",
        [(n[0], normalize_name(n[0])) for n in noms if n[0] is not None],
    )
    con.execute(
        f"""
        CREATE TABLE naissances AS
        SELECT
            CASE trim(r.sexe) WHEN '1' THEN 'M' ELSE 'F' END AS sexe,
            trim(r.preusuel) AS prenom,
            m.prenom_norm AS prenom_norm,
            CAST(trim(r.annais) AS INTEGER) AS annee,
            CAST(trim(r.nombre) AS INTEGER) AS nombre
        FROM {source} AS r
        JOIN _normalisation AS m ON m.prenom = trim(r.preusuel)
        WHERE trim(r.sexe) IN ('1', '2')
          AND regexp_matches(trim(r.annais), '^[0-9]{{4}}$')
          AND NOT starts_with(upper(trim(r.preusuel)), '_PRENOMS_RARES')
        """
    )
    con.execute("DROP TABLE _normalisation")
    con.execute("CREATE INDEX IF NOT EXISTS idx_naissances_norm ON naissances(prenom_norm)")

    lues = con.execute(f"SELECT count(*) FROM {source}").fetchone()[0]
    retenues = con.execute("SELECT count(*) FROM naissances").fetchone()[0]
    return {"lignes_csv": lues, "lignes_retenues": retenues, "lignes_ecartees": lues - retenues}


def popularite(
    con: duckdb.DuckDBPyConnection,
    prenom: str,
    sexe: str | None = None,
    variantes: tuple[str, ...] | list[str] = (),
) -> Popularite | None:
    """Année du pic et total de naissances, lus dans la base (jamais produits par le LLM).

    `sexe` : "M", "F" ou None (les deux). `variantes` : graphies à additionner (alias).
    En cas d'égalité entre deux années, on retient la plus ancienne.
    """
    cles = sorted({normalize_name(x) for x in (prenom, *variantes)} - {""})
    if not cles:
        return None
    marques = ",".join("?" * len(cles))
    requete = f"SELECT annee, sum(nombre) AS n FROM naissances WHERE prenom_norm IN ({marques})"
    params: list[str] = list(cles)
    if sexe is not None:
        requete += " AND sexe = ?"
        params.append(sexe)
    requete += " GROUP BY annee ORDER BY n DESC, annee ASC"
    lignes = con.execute(requete, params).fetchall()
    if not lignes:
        return None
    return Popularite(
        pic_annee=int(lignes[0][0]),
        total_naissances=int(sum(int(n) for _, n in lignes)),
    )


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Charge le Fichier des prénoms INSEE dans DuckDB")
    p.add_argument("--csv", required=True, type=Path, help="fichier national INSEE (CSV)")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    args.db.parent.mkdir(parents=True, exist_ok=True)
    con = connecter(args.db)
    stats = charger_insee(con, args.csv)
    bornes = con.execute("SELECT min(annee), max(annee) FROM naissances").fetchone()
    print(f"Base : {args.db}")
    print(
        f"Lignes CSV : {stats['lignes_csv']} | retenues : {stats['lignes_retenues']} | "
        f"écartées (rares, XXXX) : {stats['lignes_ecartees']}"
    )
    print(f"Années couvertes : {bornes[0]}–{bornes[1]}")
    con.close()

