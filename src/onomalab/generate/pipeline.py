"""Génération d'une fiche prénom : contexte -> modèle -> validation -> contrôles qualité.

Le modèle ne produit que le bloc éditorial et désigne ses sources par identifiant d'extrait.
Le code reconstruit les sources, injecte les chiffres, impose la confiance quand un extrait est
incertain, puis `verifier_fiche` décide. Une fiche qui ne passe pas n'est jamais renvoyée.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import duckdb
from pydantic import BaseModel, Field, ValidationError

from onomalab import __version__
from onomalab.generate.contexte import ContexteFiche, construire_contexte, incertitude_de
from onomalab.generate.llm import ClientLLM, ErreurLLM, aplatir_schema, extraire_json
from onomalab.qa.checks import ACCROCHES_BANALES, porte_un_sens, verifier_fiche
from onomalab.rag.extraits import textes_par_id
from onomalab.schema.fiche import HOOK_MAX_MOTS, Affirmation, Confiance, FichePrenom

PROMPT_VERSION = "fiche-v5"

PROMPT_SYSTEME = """Tu rédiges la fiche d'un prénom pour une vidéo courte racontée à voix haute.

RÈGLES ABSOLUES
1. Utilise UNIQUEMENT les extraits fournis, jamais ce que tu sais par ailleurs.
2. Chaque affirmation donne la liste des identifiants d'extraits qui la fondent (extrait_ids). N'écris JAMAIS un identifiant dans un texte.
3. L'origine est toujours à rédiger : les extraits sont des étymologies. Résume-la en une ou deux phrases.
4. Reformule dans un style oral et vivant. Ne recopie jamais plus de 8 mots consécutifs d'un extrait.
5. Si un extrait donne le sens d'un mot d'origine entre guillemets (par exemple « terre »), c'est la signification du prénom : écris qu'il vient d'un mot qui veut dire cela. Sinon mets "signification" à null, même si tu connais le sens par ailleurs : elle doit venir des extraits.
6. "anecdote" : seulement si un extrait en contient une ; sinon null.
7. Si un extrait porte un champ "incertitude", la confiance est "debattu" et tu présentes les hypothèses comme des hypothèses.
8. Ne cite comme source de l'origine ou de la signification que les extraits dont "titre_exact" est true.
9. N'écris aucun chiffre ni aucune date qui ne soit pas dans un extrait.
10. "accroche_hook" : 8 mots au plus (jamais plus de 11) ; elle donne envie d'écouter la suite grâce à UN fait précis tiré des extraits, sans le révéler en entier. Interdit : « Découvrez », « Plongez », « fascinant ».
11. Confiance : "atteste" (les extraits l'affirment), "debattu" (hypothèses ou désaccord), "tradition_populaire" (étymologie populaire).
12. "signification" porte UN SEUL sens, celui que le plus d'extraits donnent. N'ajoute jamais un second sens avec « aussi » ou « également ». Les autres hypothèses vont dans "origine", présentées comme des hypothèses.

SORTIE : un objet JSON, rien d'autre, conforme au schéma demandé."""


class AffirmationLLM(BaseModel):
    texte: str = Field(..., min_length=1)
    extrait_ids: list[str] = Field(..., min_length=1)
    confiance: Confiance


class SortieLLM(BaseModel):
    origine: AffirmationLLM
    signification: AffirmationLLM | None
    anecdote: AffirmationLLM | None
    accroche_hook: str = Field(..., min_length=1)
    alertes: list[str] = Field(default_factory=list)


_IDENTIFIANT = re.compile(r"\s*\(?\s*[\w-]+:[^\s()]+#\d+\s*\)?")


def nettoyer_texte(texte: str) -> str:
    """Retire les identifiants d'extraits que le modèle laisse parfois dans ses phrases."""
    t = _IDENTIFIANT.sub("", texte)
    t = re.sub(r"\s+([.,;:!?])", r"\1", t)
    return re.sub(r"\s{2,}", " ", t).strip()


class ErreurSortie(Exception):
    """La sortie du modèle est valide en JSON mais inutilisable (source inconnue, etc.)."""


@dataclass
class ResultatFiche:
    prenom: str
    fiche: FichePrenom | None
    problemes: list[str] = field(default_factory=list)
    tentatives: int = 0
    raison: str | None = None
    duree_s: float = 0.0
    tokens_sortie: int = 0
    brut: str = ""
    historique: list[str] = field(default_factory=list)
    signification_retiree: bool = False

    @property
    def ok(self) -> bool:
        return self.fiche is not None


def construire_messages(ctx: ContexteFiche) -> list[dict[str, str]]:
    extraits = [
        {
            "id": e.extrait_id,
            "titre": e.prenom,
            "titre_exact": e in ctx.exacts(),
            "texte": e.texte,
            **({"incertitude": inc} if (inc := incertitude_de(e)) else {}),
        }
        for e in ctx.extraits
    ]
    demande = {"prenom": ctx.prenom, "genre": ctx.genre, "extraits": extraits}
    return [
        {"role": "system", "content": PROMPT_SYSTEME},
        {"role": "user", "content": json.dumps(demande, ensure_ascii=False, indent=1)},
    ]


def schema_sortie() -> dict:
    return aplatir_schema(SortieLLM.model_json_schema())


def construire_fiche(ctx: ContexteFiche, sortie: SortieLLM) -> FichePrenom:
    par_id = {e.extrait_id: e for e in ctx.extraits}
    exacts = {e.extrait_id for e in ctx.exacts()}
    incertitudes: list[str] = []

    def convertir(nom: str, a: AffirmationLLM | None) -> Affirmation | None:
        if a is None:
            return None
        inconnus = [i for i in a.extrait_ids if i not in par_id]
        if inconnus:
            consigne = (
                f' Si aucun extrait ne fonde cette {nom}, mets "{nom}" à null.'
                if nom in {"signification", "anecdote"}
                else ""
            )
            raise ErreurSortie(
                f"{nom} : identifiants d'extrait inconnus {inconnus} ; valides : "
                f"{sorted(par_id)}.{consigne}"
            )
        cites = [par_id[i] for i in dict.fromkeys(a.extrait_ids)]
        if nom in {"origine", "signification"} and not any(c.extrait_id in exacts for c in cites):
            raise ErreurSortie(f"{nom} : cite uniquement des extraits dont titre_exact est false")
        confiance = a.confiance
        doutes = [d for c in cites if (d := incertitude_de(c))]
        if doutes:
            confiance = "debattu"
            incertitudes.extend(doutes)
        texte = nettoyer_texte(a.texte)
        if not texte:
            raise ErreurSortie(f"{nom} : texte vide une fois les identifiants retirés")
        return Affirmation(
            texte=texte, sources=[c.vers_source() for c in cites], confiance=confiance
        )

    origine = convertir("origine", sortie.origine)
    if origine is None:  # pragma: no cover - origine est obligatoire dans le schéma
        raise ErreurSortie("origine absente")
    signification = convertir("signification", sortie.signification)
    anecdote = convertir("anecdote", sortie.anecdote)

    alertes = list(sortie.alertes)
    sources_utilisees = {
        (s.livre, s.auteur) for a in (origine, signification, anecdote) if a for s in a.sources
    }
    if len(sources_utilisees) == 1:
        alertes.append(f"source unique : {next(iter(sources_utilisees))[0]} (à recouper)")
    if signification is None:
        alertes.append("signification non attestée dans les sources")
    if incertitudes:
        alertes.append("sources incertaines : " + ", ".join(dict.fromkeys(incertitudes)))

    return FichePrenom(
        prenom=ctx.prenom,
        genre=ctx.genre,  # type: ignore[arg-type]
        packs=ctx.packs,  # type: ignore[arg-type]
        origine=origine,
        signification=signification,
        anecdote=anecdote,
        accroche_hook=sortie.accroche_hook,
        popularite=ctx.popularite,
        alertes=list(dict.fromkeys(alertes)),
    )


SENS_MULTIPLES = re.compile(r"(?i)\b(aussi|également)\b")

ALERTE_RETRAIT = (
    "signification retirée par le code (non attestée) : vérifier que l'origine "
    "et l'accroche ne l'affirment pas"
)


def _retirer_signification(ctx: ContexteFiche, sortie: SortieLLM, dernier: bool) -> bool:
    """Met la signification à null au lieu de refuser toute la fiche.

    Immédiatement si aucun extrait ne contient de sens entre guillemets ; au dernier essai
    si le modèle en a un à disposition mais persiste à citer un autre extrait.
    """
    if sortie.signification is None:
        return False
    avec_glose = {e.extrait_id for e in ctx.extraits if porte_un_sens(e.extrait_id, e.texte)}
    if avec_glose and (not dernier or avec_glose & set(sortie.signification.extrait_ids)):
        return False
    sortie.signification = None
    return True


def _nettoyer(texte: str) -> str:
    """Retire les astérisques (formes reconstruites, gras) et les crochets vides."""
    return " ".join(re.sub(r"\*|\[\W*\]", "", texte).split())


def _probleme_accroche(hook: str) -> str | None:
    mots = len(hook.split())
    if mots > HOOK_MAX_MOTS:
        return f"trop longue ({mots} mots, maximum {HOOK_MAX_MOTS})"
    banal = [m for m in ACCROCHES_BANALES if m in hook.casefold()]
    if banal:
        return f"banale ({', '.join(banal)})"
    return None


def _reparer_accroche(client: ClientLLM, hook: str) -> tuple[str, int, list[str]]:
    """Corrige UNIQUEMENT l'accroche (appel court) au lieu de regénérer toute la fiche.

    Retourne (accroche, tokens consommés, problèmes rencontrés).
    """
    tokens, historique = 0, []
    for _ in range(2):
        probleme = _probleme_accroche(hook)
        if probleme is None:
            break
        historique.append(f"accroche {probleme} : « {hook} »")
        messages = [
            {
                "role": "system",
                "content": "Tu raccourcis des accroches de vidéo. Réponds uniquement par "
                "l'accroche corrigée, sans guillemets ni explication.",
            },
            {
                "role": "user",
                "content": f"Accroche à corriger : « {hook} »\nProblème : {probleme}.\n"
                "Réécris-la en 8 mots au plus, sans « Découvrez », « Plongez » ni « fascinant », "
                "en gardant le fait précis.",
            },
        ]
        try:
            reponse = client.generer(messages, None)
        except ErreurLLM:
            break
        tokens += _tokens(client)
        ligne = next((x for x in reponse.strip().splitlines() if x.strip()), "")
        hook = ligne.strip().strip('«»"“” ').strip() or hook
    return hook, tokens, historique


def _tokens(client: ClientLLM) -> int:
    return int((getattr(client, "dernier_usage", None) or {}).get("completion") or 0)


def _resume_validation(e: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(x) for x in err['loc'])} : {err['msg']}" for err in e.errors())


class Journal:
    """Journal des exécutions (JSONL) : modèle, version du prompt, extraits, résultat."""

    def __init__(self, chemin: str | Path):
        self.chemin = Path(chemin)

    def ecrire(self, enregistrement: dict) -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        with self.chemin.open("a", encoding="utf-8") as f:
            f.write(json.dumps(enregistrement, ensure_ascii=False) + "\n")


def produire_fiche(
    con: duckdb.DuckDBPyConnection,
    prenom: str,
    client: ClientLLM,
    *,
    packs: tuple[str, ...] = ("francais",),
    essais: int = 3,
    journal: Journal | None = None,
) -> ResultatFiche:
    debut = time.monotonic()
    ctx = construire_contexte(con, prenom, packs)
    historique: list[str] = []
    resultat = _generer(ctx, client, essais, historique)
    resultat.historique = historique
    resultat.duree_s = round(time.monotonic() - debut, 2)
    if journal is not None:
        journal.ecrire(
            {
                "run_id": uuid.uuid4().hex[:8],
                "date": datetime.now(UTC).isoformat(timespec="seconds"),
                "prenom": prenom,
                "fournisseur": client.fournisseur,
                "modele": client.modele,
                "prompt": PROMPT_VERSION,
                "onomalab": __version__,
                "extraits": [e.extrait_id for e in ctx.extraits],
                "ok": resultat.ok,
                "tentatives": resultat.tentatives,
                "raison": resultat.raison,
                "problemes": resultat.problemes,
                "duree_s": resultat.duree_s,
                "tokens_sortie": resultat.tokens_sortie,
                "historique": resultat.historique,
                **({} if resultat.ok else {"brut": resultat.brut[:1500]}),
            }
        )
    return resultat


def _generer(
    ctx: ContexteFiche, client: ClientLLM, essais: int, historique: list[str]
) -> ResultatFiche:
    if not ctx.extraits:
        return ResultatFiche(ctx.prenom, None, raison="non attesté : aucun extrait indexé")
    if not ctx.exacts():
        return ResultatFiche(
            ctx.prenom,
            None,
            raison="non attesté : aucun extrait au titre exact (graphies voisines)",
        )
    if ctx.genre is None:
        return ResultatFiche(ctx.prenom, None, raison="genre inconnu : absent du fichier INSEE")

    messages = construire_messages(ctx)
    schema = schema_sortie()
    textes = textes_par_id(ctx.extraits)
    problemes: list[str] = []
    tokens = 0
    brut = ""
    for essai in range(1, essais + 1):
        brut = ""
        compte = False
        try:
            compte = False
            brut = client.generer(messages, schema)
            tokens += _tokens(client)
            compte = True
            sortie = SortieLLM.model_validate(extraire_json(brut))
            hook, tokens_hook, trace = _reparer_accroche(client, sortie.accroche_hook)
            tokens += tokens_hook
            historique.extend(f"essai {essai} : {t}" for t in trace)
            sortie.accroche_hook = _nettoyer(hook)
            for champ in (sortie.origine, sortie.signification, sortie.anecdote):
                if champ is not None:
                    champ.texte = _nettoyer(champ.texte)
            retiree = _retirer_signification(ctx, sortie, dernier=essai == essais)
            fiche = construire_fiche(ctx, sortie)
            # le modèle recopie parfois des identifiants d'extraits dans les alertes
            fiche.alertes = [a for a in fiche.alertes if not re.fullmatch(r"[\w-]+:\S+#\d+", a)]
            if retiree:
                fiche.alertes.append(ALERTE_RETRAIT)
                historique.append(f"essai {essai} : signification retirée par le code")
            if any(e.extrait_id.startswith("prive-") for e in ctx.extraits):
                fiche.alertes.append("usage privé : source protégée consultée, ne pas publier")
            problemes = verifier_fiche(fiche, textes)
            sig = fiche.signification
            if sig and SENS_MULTIPLES.search(sig.texte):
                if essai < essais:
                    problemes.append("signification : garde UN SEUL sens, sans « aussi »")
                else:
                    fiche.alertes.append("plusieurs sens réunis dans la signification")
            if sig and {s.extrait_id.split(":")[0] for s in sig.sources} == {"superprenom"}:
                mieux = [
                    e.extrait_id
                    for e in ctx.extraits
                    if not e.extrait_id.startswith(("superprenom:", "prive-web:"))
                    and porte_un_sens(e.extrait_id, e.texte)
                ]
                if mieux and essai < essais:
                    problemes.append(
                        "signification : tu ne cites que superprenom ; donne le sens des "
                        f"extraits {mieux[:4]} et cite-les, ou mets null s'ils n'en donnent pas"
                    )
                else:
                    fiche.alertes.append("sens tiré de la seule source d'appoint")
            if not problemes:
                return ResultatFiche(
                    ctx.prenom,
                    fiche,
                    tentatives=essai,
                    tokens_sortie=tokens,
                    signification_retiree=retiree,
                )
        except ErreurLLM as e:
            if not compte:
                tokens += _tokens(client)  # une réponse tronquée a quand même consommé des tokens
            problemes = [str(e)]
            if "tronquée" in str(e) or "réponse vide" in str(e):
                return ResultatFiche(
                    ctx.prenom, None, problemes, essai, "réponse tronquée ou vide",
                    tokens_sortie=tokens,
                )  # fmt: skip
            if "connexion impossible" in str(e) or str(e).startswith("HTTP"):
                return ResultatFiche(
                    ctx.prenom,
                    None,
                    problemes,
                    essai,
                    "fournisseur en erreur",
                    tokens_sortie=tokens,
                )
        except ValidationError as e:
            problemes = [_resume_validation(e)]
        except ErreurSortie as e:
            problemes = [str(e)]
        historique.append(f"essai {essai} : " + " | ".join(problemes)[:300])
        messages = [
            *messages,
            {"role": "assistant", "content": brut or "(réponse vide)"},
            {
                "role": "user",
                "content": "Ta réponse est refusée : "
                + " | ".join(problemes)
                + ". Corrige et renvoie uniquement le JSON complet.",
            },
        ]
    return ResultatFiche(
        ctx.prenom,
        None,
        problemes,
        essais,
        "contrôles non satisfaits",
        tokens_sortie=tokens,
        brut=brut,
    )
