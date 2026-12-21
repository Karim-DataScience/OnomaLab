"""Ingestion du Fichier des prénoms de l'INSEE dans DuckDB.

Deux formats de fichier national CSV sont reconnus :
- édition 2026 (naissances 1900-2025) : sexe, prenom, periode, valeur, rang
- anciennes éditions : sexe, preusuel, annais, nombre

Points communs :
- sexe : 1 = masculin, 2 = féminin
- les effectifs (valeur / nombre) sont arrondis au multiple de 5 : ce sont des ordres de grandeur
- les accents sont absents ou variables selon les éditions : on compare donc sur la forme
  normalisée (`prenom_norm`)
- dans les anciennes éditions, les prénoms rares (`_PRENOMS_RARES`) et l'année `XXXX` sont écartés

Le fichier est à télécharger à la main depuis le site de l'INSEE (voir DATA_LICENSES.md).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import duckdb

from onomalab.console import utf8_stdout
from onomalab.normalize import normalize_name
from onomalab.schema.fiche import Popularite


@dataclass(frozen=True)
class FormatInsee:
    nom: str
    prenom: str
    annee: str
    nombre: str


FORMATS = (
    FormatInsee("2026 (sexe, prenom, periode, valeur)", "prenom", "periode", "valeur"),
    FormatInsee("ancien (sexe, preusuel, annais, nombre)", "preusuel", "annais", "nombre"),
)


def connecter(chemin: str | Path = ":memory:") -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(chemin))


def _lecture_csv(csv_path: Path) -> str:
    chemin = str(csv_path).replace("\\", "/").replace("'", "''")
    return f"read_csv('{chemin}', all_varchar=true, header=true, normalize_names=true)"


def detecter_format(colonnes: set[str]) -> FormatInsee:
    for fmt in FORMATS:
        if {"sexe", fmt.prenom, fmt.annee, fmt.nombre} <= colonnes:
            return fmt
    attendus = " ou ".join(f.nom for f in FORMATS)
    raise ValueError(
        f"format INSEE non reconnu : colonnes trouvées {sorted(colonnes)} ; attendu : {attendus}"
    )


def charger_insee(con: duckdb.DuckDBPyConnection, csv_path: str | Path) -> dict[str, int | str]:
    """(Re)crée la table `naissances` et retourne des statistiques de chargement."""
    csv_path = Path(csv_path)
    if not csv_path.is_file():
        raise FileNotFoundError(csv_path)
    source = _lecture_csv(csv_path)

    colonnes = {d[0] for d in con.execute(f"SELECT * FROM {source} LIMIT 0").description}
    fmt = detecter_format(colonnes)

    con.execute("DROP TABLE IF EXISTS naissances")
    con.execute("DROP TABLE IF EXISTS _normalisation")
    con.execute("CREATE TEMP TABLE _normalisation (prenom VARCHAR, prenom_norm VARCHAR)")
    noms = con.execute(f"SELECT DISTINCT trim({fmt.prenom}) FROM {source}").fetchall()
    con.executemany(
        "INSERT INTO _normalisation VALUES (?, ?)",
        [(n[0], normalize_name(n[0])) for n in noms if n[0] is not None],
    )
    con.execute(
        f"""
        CREATE TABLE naissances AS
        SELECT
            CASE trim(r.sexe) WHEN '1' THEN 'M' ELSE 'F' END AS sexe,
            trim(r.{fmt.prenom}) AS prenom,
            m.prenom_norm AS prenom_norm,
            CAST(trim(r.{fmt.annee}) AS INTEGER) AS annee,
            TRY_CAST(trim(r.{fmt.nombre}) AS INTEGER) AS nombre
        FROM {source} AS r
        JOIN _normalisation AS m ON m.prenom = trim(r.{fmt.prenom})
        WHERE trim(r.sexe) IN ('1', '2')
          AND regexp_matches(trim(r.{fmt.annee}), '^[0-9]{{4}}$')
          AND NOT starts_with(upper(trim(r.{fmt.prenom})), '_PRENOMS_RARES')
          AND TRY_CAST(trim(r.{fmt.nombre}) AS INTEGER) IS NOT NULL
        """
    )
    con.execute("DROP TABLE _normalisation")
    con.execute("CREATE INDEX IF NOT EXISTS idx_naissances_norm ON naissances(prenom_norm)")

    lues = con.execute(f"SELECT count(*) FROM {source}").fetchone()[0]
    retenues = con.execute("SELECT count(*) FROM naissances").fetchone()[0]
    return {
        "format": fmt.nom,
        "lignes_csv": lues,
        "lignes_retenues": retenues,
        "lignes_ecartees": lues - retenues,
    }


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
    utf8_stdout()
    p = argparse.ArgumentParser(description="Charge le Fichier des prénoms INSEE dans DuckDB")
    p.add_argument("--csv", required=True, type=Path, help="fichier national INSEE (CSV)")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    args.db.parent.mkdir(parents=True, exist_ok=True)
    con = connecter(args.db)
    stats = charger_insee(con, args.csv)
    bornes = con.execute("SELECT min(annee), max(annee) FROM naissances").fetchone()
    print(f"Base : {args.db}")
    print(f"Format reconnu : {stats['format']}")
    print(
        f"Lignes CSV : {stats['lignes_csv']} | retenues : {stats['lignes_retenues']} | "
        f"écartées : {stats['lignes_ecartees']}"
    )
    print(f"Années couvertes : {bornes[0]}–{bornes[1]}")
    con.close()
