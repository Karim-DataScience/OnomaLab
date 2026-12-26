"""Contrôles qualité d'une fiche avant passage en vidéo."""

from __future__ import annotations

import re

from onomalab.qa.copy_check import longest_common_run
from onomalab.schema.fiche import FichePrenom

MAX_MOTS_COPIES = 10  # violation si la suite commune dépasse 10 mots
ACCROCHES_BANALES = ("découvrez", "plongez", "fascinant")
GLOSE = re.compile(r"«[^»]{2,}»|“[^”]{2,}”")  # sens donné entre guillemets : « terre », « cerf »
AFFIRME_UN_SENS = re.compile(r"signifie\b|signifiant|veu(?:t|lent) dire|désignant", re.IGNORECASE)
GLOSE_ENTRE_PARENTHESES = re.compile(r"\([a-zàâçéèêëîïôûù ]{3,}\)")  # leo (lion)


def verifier_fiche(
    fiche: FichePrenom,
    extraits: dict[str, str],
    max_mots_copies: int = MAX_MOTS_COPIES,
) -> list[str]:
    """Retourne la liste des problèmes (vide = fiche acceptable).

    `extraits` : extrait_id -> texte de l'extrait récupéré pour cette fiche.
    """
    problemes: list[str] = []
    hook = fiche.accroche_hook.casefold()
    banal = [m for m in ACCROCHES_BANALES if m in hook]
    if banal:
        problemes.append(f"accroche banale ({', '.join(banal)}) : un fait précis, sans formule")
    for nom, aff in (
        ("origine", fiche.origine),
        ("signification", fiche.signification),
        ("anecdote", fiche.anecdote),
    ):
        if aff is None:
            continue
        for src in aff.sources:
            texte_source = extraits.get(src.extrait_id)
            if texte_source is None:
                problemes.append(f"{nom} : extrait inconnu {src.extrait_id!r}")
                continue
            run = longest_common_run(aff.texte, texte_source)
            if run > max_mots_copies:
                problemes.append(
                    f"{nom} : copie de {run} mots consécutifs depuis {src.extrait_id!r}"
                )
        if aff.confiance == "debattu" and not fiche.alertes:
            problemes.append(f"{nom} : confiance 'debattu' sans alerte explicite")
    if not any(GLOSE.search(t) or GLOSE_ENTRE_PARENTHESES.search(t) for t in extraits.values()):
        for nom, texte in (
            ("origine", fiche.origine.texte),
            ("anecdote", fiche.anecdote.texte if fiche.anecdote else ""),
            ("accroche", fiche.accroche_hook),
        ):
            if AFFIRME_UN_SENS.search(texte):
                problemes.append(
                    f"{nom} : affirme un sens alors qu'aucun extrait n'en donne ; "
                    "dis seulement de quelle langue ou de quel nom vient le prénom"
                )
    sig = fiche.signification
    if sig is not None:
        textes = [extraits.get(src.extrait_id, "") for src in sig.sources]
        if not any(GLOSE.search(t) for t in textes):
            problemes.append(
                "signification : aucun extrait cité ne donne un sens entre guillemets « … » ; "
                'si le sens n\'est pas dans les extraits, mets "signification" à null'
            )
    return problemes
