"""Extraits indexés : une entrée de source = un extrait citable.

L'indexation est refusée tant que la licence de la source n'est pas marquée `verifie`
dans le `pack.yaml` du pack concerné.
"""

from __future__ import annotations

import duckdb
from pydantic import BaseModel, Field

from onomalab.normalize import normalize_name
from onomalab.schema.fiche import PackId, Source
from onomalab.schema.pack import PackConfig


class SourceNonVerifiee(Exception):
    """La source n'est pas déclarée, ou sa licence n'est pas vérifiée."""


class Extrait(BaseModel):
    extrait_id: str = Field(..., min_length=1)
    source_id: str = Field(..., min_length=1)
    pack: PackId
    prenom: str = Field(..., min_length=1)
    texte: str = Field(..., min_length=1)
    livre: str
    auteur: str
    annee: int
    page: str | None = None
    langue_origine: str | None = None
    licence: str
    notes: str = ""
    fiable: bool = True  # False : texte incomplet ou douteux, jamais indexé

    @property
    def prenom_norm(self) -> str:
        return normalize_name(self.prenom)

    def vers_source(self) -> Source:
        return Source(
            livre=self.livre,
            auteur=self.auteur,
            annee=self.annee,
            page=self.page,
            extrait_id=self.extrait_id,
        )


_COLONNES = (
    "extrait_id",
    "source_id",
    "pack",
    "prenom",
    "prenom_norm",
    "texte",
    "livre",
    "auteur",
    "annee",
    "page",
    "langue_origine",
    "licence",
    "notes",
    "fiable",
)


def creer_table_extraits(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS extraits (
            extrait_id VARCHAR PRIMARY KEY,
            source_id VARCHAR,
            pack VARCHAR,
            prenom VARCHAR,
            prenom_norm VARCHAR,
            texte VARCHAR,
            livre VARCHAR,
            auteur VARCHAR,
            annee INTEGER,
            page VARCHAR,
            langue_origine VARCHAR,
            licence VARCHAR,
            notes VARCHAR,
            fiable BOOLEAN
        )
        """
    )


def _verifier_sources(extraits: list[Extrait], pack_cfg: PackConfig) -> list[str]:
    declarees = {s.id: s for s in pack_cfg.sources}
    ids = sorted({e.source_id for e in extraits})
    for sid in ids:
        source = declarees.get(sid)
        if source is None:
            raise SourceNonVerifiee(f"source {sid!r} absente de packs/{pack_cfg.id}/pack.yaml")
        if source.statut != "verifie":
            raise SourceNonVerifiee(
                f"source {sid!r} : statut {source.statut!r}. Vérifier la licence, la noter dans "
                "DATA_LICENSES.md, puis passer le statut à 'verifie' dans "
                f"packs/{pack_cfg.id}/pack.yaml"
            )
    return ids


def indexer_extraits(
    con: duckdb.DuckDBPyConnection, extraits: list[Extrait], pack_cfg: PackConfig
) -> int:
    """Indexe les extraits fiables (remplace ceux des mêmes sources). Retourne le nombre inséré.

    Les extraits `fiable=False` (texte incomplet) sont écartés, jamais indexés.
    """
    for e in extraits:
        if e.pack != pack_cfg.id:
            raise ValueError(f"extrait {e.extrait_id!r} du pack {e.pack!r} ≠ {pack_cfg.id!r}")
    ids = _verifier_sources(extraits, pack_cfg)
    creer_table_extraits(con)
    con.executemany("DELETE FROM extraits WHERE source_id = ?", [(i,) for i in ids])
    lignes = [
        (
            e.extrait_id,
            e.source_id,
            e.pack,
            e.prenom,
            e.prenom_norm,
            e.texte,
            e.livre,
            e.auteur,
            e.annee,
            e.page,
            e.langue_origine,
            e.licence,
            e.notes,
            e.fiable,
        )
        for e in extraits
        if e.fiable
    ]
    marques = ",".join("?" * len(_COLONNES))
    con.executemany(f"INSERT INTO extraits VALUES ({marques})", lignes)
    return len(lignes)


def chercher(
    con: duckdb.DuckDBPyConnection,
    prenom: str,
    pack: str | None = None,
    variantes: tuple[str, ...] | list[str] = (),
) -> list[Extrait]:
    """Récupération sur la forme normalisée, avec variantes (alias) optionnelles.

    Les extraits dont le titre est EXACTEMENT `prenom` (accents compris) passent en premier :
    « Clément » avant « Clement » (page d'un nom anglais), « Chloé » avant « Chloe ».
    """
    cles = sorted({normalize_name(x) for x in (prenom, *variantes)} - {""})
    if not cles:
        return []
    marques = ",".join("?" * len(cles))
    requete = f"SELECT {', '.join(c for c in _COLONNES if c != 'prenom_norm')} "
    requete += f"FROM extraits WHERE prenom_norm IN ({marques})"
    params: list[str] = list(cles)
    if pack is not None:
        requete += " AND pack = ?"
        params.append(pack)
    requete += " ORDER BY (prenom = ?) DESC, source_id, extrait_id"
    params.append(prenom)
    colonnes = [c for c in _COLONNES if c != "prenom_norm"]
    return [
        Extrait(**dict(zip(colonnes, ligne, strict=True)))
        for ligne in con.execute(requete, params).fetchall()
    ]


def textes_par_id(extraits: list[Extrait]) -> dict[str, str]:
    """Format attendu par `qa.verifier_fiche`."""
    return {e.extrait_id: e.texte for e in extraits}
