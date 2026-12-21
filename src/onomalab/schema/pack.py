"""Configuration d'un pack (une langue / un compte)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from onomalab.schema.fiche import PackId


class SourcePack(BaseModel):
    id: str
    nom: str
    type: Literal["livre", "base_structuree", "web", "dictionnaire_en_ligne"]
    statut: Literal["a_verifier", "verifie", "ecarte"] = "a_verifier"
    licence: str = "a verifier"
    notes: str = ""


class PackConfig(BaseModel):
    id: PackId
    compte: str
    langue: str
    systemes_ecriture: list[str] = Field(default_factory=list)
    graphie_obligatoire: bool = False
    relecture_native: bool = False
    sources: list[SourcePack] = Field(default_factory=list)
    notes: str = ""


def load_pack(path: str | Path) -> PackConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig"))
    return PackConfig.model_validate(data)
