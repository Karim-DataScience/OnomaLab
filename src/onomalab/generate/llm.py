"""Clients de modèles de langage : Ollama, LM Studio, OpenAI et serveurs compatibles.

Un seul contrat (`ClientLLM`) : le reste du projet ne sait pas quel fournisseur répond.
- ollama    : API native `/api/chat` (le schéma JSON est passé dans `format`)
- lmstudio  : API compatible OpenAI, par défaut http://localhost:1234/v1
- openai    : API OpenAI ; la clé est lue dans une variable d'environnement, jamais dans un fichier
- compatible: n'importe quel serveur compatible OpenAI (--url obligatoire)

La sortie du modèle n'est jamais crue : elle est revalidée par `pipeline.py`.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol

URL_OLLAMA = "http://localhost:11434"
URL_LMSTUDIO = "http://localhost:1234/v1"
URL_OPENAI = "https://api.openai.com/v1"
MODES_JSON = ("json_schema", "json_object", "aucun")


class ErreurLLM(Exception):
    """Fournisseur injoignable, réponse HTTP en erreur ou réponse inexploitable."""


MESSAGE_TRONQUE = (
    "réponse tronquée : le plafond de tokens a été atteint avant la fin du JSON. Causes "
    "possibles : modèle à raisonnement (tokens dépensés à réfléchir), ou boucle de répétition "
    "(fréquente à température 0). Essayer : un plafond plus haut pour mesurer, --temperature 0.2, "
    "un autre modèle, ou --sans-raisonnement (Ollama)"
)


class ClientLLM(Protocol):
    fournisseur: str
    modele: str

    def generer(self, messages: list[dict[str, str]], schema: dict | None = None) -> str: ...

    def lister_modeles(self) -> list[str]: ...


def _requete(
    url: str,
    donnees: dict | None = None,
    entetes: dict[str, str] | None = None,
    delai: float = 300.0,
) -> dict[str, Any]:
    corps = None if donnees is None else json.dumps(donnees).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=corps,
        headers={"Content-Type": "application/json", **(entetes or {})},
        method="GET" if donnees is None else "POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:400]
        raise ErreurLLM(f"HTTP {e.code} sur {url} : {detail}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErreurLLM(f"connexion impossible à {url} : {e}") from e
    except json.JSONDecodeError as e:
        raise ErreurLLM(f"réponse non JSON de {url}") from e


@dataclass
class ClientOllama:
    modele: str
    url: str = URL_OLLAMA
    temperature: float = 0.2
    delai: float = 300.0
    max_tokens: int | None = None
    sans_raisonnement: bool = False
    fournisseur: str = "ollama"
    dernier_usage: dict | None = field(default=None, repr=False)

    def generer(self, messages: list[dict[str, str]], schema: dict | None = None) -> str:
        charge: dict[str, Any] = {
            "model": self.modele,
            "messages": messages,
            "stream": False,
            "options": {"temperature": self.temperature},
        }
        if schema is not None:
            charge["format"] = schema
        if self.max_tokens:
            charge["options"]["num_predict"] = self.max_tokens
        if self.sans_raisonnement:
            charge["think"] = False
        data = _requete(f"{self.url.rstrip('/')}/api/chat", charge, delai=self.delai)
        self.dernier_usage = {
            "prompt": data.get("prompt_eval_count"),
            "completion": data.get("eval_count"),
            "fin": data.get("done_reason"),
        }
        if data.get("done_reason") == "length":
            raise ErreurLLM(MESSAGE_TRONQUE)
        try:
            return data["message"]["content"]
        except (KeyError, TypeError) as e:
            raise ErreurLLM(f"réponse Ollama inattendue : {str(data)[:200]}") from e

    def lister_modeles(self) -> list[str]:
        data = _requete(f"{self.url.rstrip('/')}/api/tags", delai=30)
        return [m["name"] for m in data.get("models", [])]


@dataclass
class ClientOpenAICompatible:
    modele: str
    url: str
    cle: str | None = None
    mode_json: str = "json_schema"
    temperature: float = 0.2
    delai: float = 300.0
    max_tokens: int | None = None
    fournisseur: str = "compatible"
    effort: str | None = None  # reasoning_effort : "none" coupe le raisonnement
    dernier_usage: dict | None = field(default=None, repr=False)

    def _entetes(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.cle}"} if self.cle else {}

    def generer(self, messages: list[dict[str, str]], schema: dict | None = None) -> str:
        charge: dict[str, Any] = {
            "model": self.modele,
            "messages": messages,
            "temperature": self.temperature,
        }
        if schema is not None and self.mode_json == "json_schema":
            charge["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "fiche_prenom", "schema": schema},
            }
        elif schema is not None and self.mode_json == "json_object":
            charge["response_format"] = {"type": "json_object"}
        if self.max_tokens:
            charge["max_tokens"] = self.max_tokens
        if self.effort:
            charge["reasoning_effort"] = self.effort
        data = _requete(
            f"{self.url.rstrip('/')}/chat/completions", charge, self._entetes(), self.delai
        )
        usage = data.get("usage") or {}
        try:
            choix = data["choices"][0]
            message = choix["message"]
        except (KeyError, IndexError, TypeError) as e:
            raise ErreurLLM(f"réponse inattendue : {str(data)[:200]}") from e
        fin = choix.get("finish_reason")
        self.dernier_usage = {
            "prompt": usage.get("prompt_tokens"),
            "completion": usage.get("completion_tokens"),
            "fin": fin,
        }
        if fin == "length":
            raise ErreurLLM(MESSAGE_TRONQUE)
        contenu = message.get("content") or ""
        if not contenu.strip() and message.get("reasoning_content"):
            raise ErreurLLM(
                "réponse vide : le modèle n'a renvoyé que son raisonnement (reasoning_content)"
            )
        return contenu

    def lister_modeles(self) -> list[str]:
        data = _requete(f"{self.url.rstrip('/')}/models", entetes=self._entetes(), delai=30)
        return [m["id"] for m in data.get("data", [])]


def creer_client(
    fournisseur: str,
    modele: str,
    url: str | None = None,
    mode_json: str | None = None,
    cle_env: str = "OPENAI_API_KEY",
    delai: float = 300.0,
    max_tokens: int | None = None,
    sans_raisonnement: bool = False,
    temperature: float = 0.2,
) -> ClientLLM:
    if mode_json is not None and mode_json not in MODES_JSON:
        raise ValueError(f"mode JSON inconnu : {mode_json!r} (attendu : {', '.join(MODES_JSON)})")
    if sans_raisonnement and fournisseur not in ("ollama", "lmstudio"):
        raise ValueError("--sans-raisonnement n'est géré que pour Ollama et LM Studio")
    if fournisseur == "ollama":
        return ClientOllama(
            modele=modele,
            url=url or URL_OLLAMA,
            delai=delai,
            max_tokens=max_tokens,
            sans_raisonnement=sans_raisonnement,
            temperature=temperature,
        )
    if fournisseur == "lmstudio":
        return ClientOpenAICompatible(
            modele, url or URL_LMSTUDIO, None, mode_json or "json_schema", delai=delai,
            max_tokens=max_tokens, temperature=temperature, fournisseur="lmstudio",
            effort="none" if sans_raisonnement else None,
        )  # fmt: skip
    if fournisseur == "openai":
        cle = os.environ.get(cle_env)
        if not cle:
            raise ErreurLLM(f"variable d'environnement {cle_env} absente (clé API OpenAI)")
        return ClientOpenAICompatible(
            modele, url or URL_OPENAI, cle, mode_json or "json_schema", delai=delai,
            max_tokens=max_tokens, temperature=temperature, fournisseur="openai",
        )  # fmt: skip
    if fournisseur == "compatible":
        if not url:
            raise ValueError("--url obligatoire pour un serveur compatible OpenAI")
        return ClientOpenAICompatible(
            modele, url, os.environ.get(cle_env), mode_json or "json_schema", delai=delai,
            max_tokens=max_tokens, temperature=temperature,
        )  # fmt: skip
    raise ValueError(f"fournisseur inconnu : {fournisseur!r}")


def aplatir_schema(schema: dict) -> dict:
    """Remplace les `$ref` par leur définition : certains serveurs ne les gèrent pas."""
    definitions = schema.get("$defs", {})

    def resoudre(noeud: Any) -> Any:
        if isinstance(noeud, dict):
            if "$ref" in noeud:
                return resoudre(definitions[noeud["$ref"].rsplit("/", 1)[-1]])
            return {k: resoudre(v) for k, v in noeud.items() if k != "$defs"}
        if isinstance(noeud, list):
            return [resoudre(x) for x in noeud]
        return noeud

    return resoudre(schema)


def extraire_json(texte: str) -> dict:
    """Premier objet JSON de la réponse (retire les blocs <think> et les clôtures ```)."""
    t = re.sub(r"<think>.*?</think>", "", texte, flags=re.DOTALL)
    debut = t.find("{")
    if debut < 0:
        raise ErreurLLM("aucun objet JSON dans la réponse du modèle")
    try:
        objet, _ = json.JSONDecoder().raw_decode(t[debut:])
    except json.JSONDecodeError as e:
        raise ErreurLLM(f"JSON invalide dans la réponse du modèle : {e}") from e
    if not isinstance(objet, dict):
        raise ErreurLLM("la réponse du modèle n'est pas un objet JSON")
    return objet
