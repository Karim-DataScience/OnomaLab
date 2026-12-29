"""Assemblage du contexte d'une fiche : tout ce que le code sait AVANT d'appeler le modèle.

Le genre et la popularité viennent de la base INSEE (jamais du modèle). Les extraits sont ceux
indexés ; le titre exact (accents compris) passe en premier.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import duckdb

from onomalab.ingest.insee import popularite
from onomalab.normalize import normalize_name
from onomalab.rag.extraits import Extrait, chercher
from onomalab.schema.fiche import Popularite

SEUIL_GENRE = 0.9  # au moins 90 % des naissances d'un sexe pour parler de prénom M ou F


@dataclass
class ContexteFiche:
    prenom: str
    genre: str | None
    extraits: list[Extrait]
    popularite: Popularite | None
    packs: list[str] = field(default_factory=lambda: ["francais"])

    def exacts(self) -> list[Extrait]:
        return [e for e in self.extraits if est_titre_exact(e, self.prenom)]


def est_titre_exact(extrait: Extrait, prenom: str) -> bool:
    return extrait.prenom.casefold() == prenom.casefold()


def incertitude_de(extrait: Extrait) -> str | None:
    m = re.search(r"incertitude : ([^;]+)", extrait.notes)
    return m.group(1).strip() if m else None


def genre_insee(con: duckdb.DuckDBPyConnection, prenom: str) -> str | None:
    """M, F ou Mixte d'après la répartition des naissances par sexe ; None si inconnu."""
    try:
        lignes = con.execute(
            "SELECT sexe, sum(nombre) FROM naissances WHERE prenom_norm = ? GROUP BY sexe",
            [normalize_name(prenom)],
        ).fetchall()
    except duckdb.CatalogException:
        return None
    totaux = {sexe: int(n) for sexe, n in lignes}
    total = sum(totaux.values())
    if total == 0:
        return None
    if totaux.get("M", 0) / total >= SEUIL_GENRE:
        return "M"
    if totaux.get("F", 0) / total >= SEUIL_GENRE:
        return "F"
    return "Mixte"


def construire_contexte(
    con: duckdb.DuckDBPyConnection,
    prenom: str,
    packs: tuple[str, ...] = ("francais",),
    max_extraits: int = 12,
) -> ContexteFiche:
    extraits: dict[str, Extrait] = {}
    for pack in packs:
        try:
            for e in chercher(con, prenom, pack=pack):
                extraits.setdefault(e.extrait_id, e)
        except duckdb.CatalogException:
            break  # aucune table d'extraits : rien n'a encore été indexé
    ordonnes = sorted(extraits.values(), key=lambda e: not est_titre_exact(e, prenom))
    try:
        pop = popularite(con, prenom)
    except duckdb.CatalogException:
        pop = None
    return ContexteFiche(
        prenom=prenom,
        genre=genre_insee(con, prenom),
        extraits=ordonnes[:max_extraits],
        popularite=pop,
        packs=list(packs),
    )
