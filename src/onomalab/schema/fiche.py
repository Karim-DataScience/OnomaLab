"""Contrat de données d'une fiche prénom.

Le LLM remplit le bloc éditorial ; le bloc data est injecté par le code (DuckDB).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

PackId = Literal["francais", "amazigh", "hebreu", "turc", "perse"]
Confiance = Literal["atteste", "debattu", "tradition_populaire"]

# Packs dont l'écriture d'origine est l'atout visuel : la graphie y est obligatoire.
PACKS_GRAPHIE_OBLIGATOIRE: frozenset[str] = frozenset({"amazigh", "hebreu", "perse"})
HOOK_MAX_MOTS = 11  # "moins de 12 mots"


class Source(BaseModel):
    livre: str = Field(..., min_length=1)
    auteur: str = Field(..., min_length=1)
    annee: int
    page: str | None = None
    extrait_id: str = Field(
        ..., min_length=1, description="Lien strict vers l'ID de l'extrait indexé"
    )


class Affirmation(BaseModel):
    texte: str = Field(..., min_length=1, description="Reformulation, jamais copiée mot à mot")
    sources: list[Source] = Field(..., min_length=1)  # bloque toute affirmation sans source
    confiance: Confiance


class Graphie(BaseModel):
    ecriture_originale: str = Field(..., min_length=1)  # ex. ⵢⴰⵏⵉⵙ ou יוֹחָנָן
    systeme: str = Field(..., min_length=1)  # "Tifinagh", "Hébreu", "Perso-arabe"
    phonetique: str = Field(
        ..., min_length=1, description="Guide de prononciation pour la synthèse vocale"
    )


class Popularite(BaseModel):
    """Données chiffrées lues dans DuckDB, jamais produites par le LLM."""

    pic_annee: int | None = None
    total_naissances: int | None = Field(default=None, ge=0)


class FichePrenom(BaseModel):
    prenom: str = Field(..., min_length=1)
    genre: Literal["M", "F", "Mixte"]
    packs: list[PackId] = Field(..., min_length=1)  # routage multi-comptes
    graphie: Graphie | None = None

    # Bloc éditorial (LLM)
    origine: Affirmation
    signification: Affirmation | None = None  # None : non attestée dans les sources
    anecdote: Affirmation | None = None
    accroche_hook: str = Field(..., min_length=1)

    # Bloc data (code Python / DuckDB)
    popularite: Popularite | None = None
    fete_calendrier: str | None = None

    # Contrôle qualité
    alertes: list[str] = Field(default_factory=list)

    @field_validator("accroche_hook")
    @classmethod
    def _hook_court(cls, v: str) -> str:
        n = len(v.split())
        if n > HOOK_MAX_MOTS:
            raise ValueError(f"accroche trop longue ({n} mots, maximum {HOOK_MAX_MOTS})")
        return v

    @model_validator(mode="after")
    def _graphie_si_requise(self) -> FichePrenom:
        requis = PACKS_GRAPHIE_OBLIGATOIRE.intersection(self.packs)
        if requis and self.graphie is None:
            raise ValueError(f"graphie obligatoire pour les packs : {sorted(requis)}")
        return self

    def affirmations(self) -> list[Affirmation]:
        return [a for a in (self.origine, self.signification, self.anecdote) if a is not None]
