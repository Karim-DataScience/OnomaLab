"""Évaluation d'un modèle sur un lot de prénoms : mêmes prénoms, mêmes contrôles, comparables.

Mesures déduites des données, sans jugement humain :
- fiches produites / refusées (et pourquoi) ;
- « signification inventée » : une signification est donnée alors qu'aucun extrait cité ne contient
  de glose entre guillemets (“ … ”) ; c'est un indice d'invention, à relire ;
- « signification manquée » : aucune signification alors qu'un extrait au titre exact a une glose ;
- essais moyens, durée moyenne, tokens générés.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from onomalab.console import utf8_stdout
from onomalab.generate.cli import ajouter_arguments_modele, client_depuis_arguments
from onomalab.generate.contexte import construire_contexte
from onomalab.generate.llm import ClientLLM, ErreurLLM
from onomalab.generate.pipeline import PROMPT_VERSION, Journal, produire_fiche
from onomalab.ingest.insee import connecter

GLOSE = re.compile(r"«[^»]{2,}»")


def choisir_prenoms(con: duckdb.DuckDBPyConnection, n: int, pack: str = "francais") -> list[str]:
    """n prénoms ayant des extraits, dans un ordre fixe mais sans lien avec l'alphabet."""
    lignes = con.execute(
        "SELECT DISTINCT prenom FROM extraits WHERE pack = ? ORDER BY md5(prenom) LIMIT ?",
        [pack, n],
    ).fetchall()
    return [x[0] for x in lignes]


def evaluer(
    con: duckdb.DuckDBPyConnection,
    client: ClientLLM,
    prenoms: list[str],
    essais: int = 3,
    journal: Journal | None = None,
) -> dict:
    lignes: list[dict] = []
    for prenom in prenoms:
        ctx = construire_contexte(con, prenom)
        res = produire_fiche(con, prenom, client, essais=essais, journal=journal)
        texte_par_id = {e.extrait_id: e.texte for e in ctx.extraits}
        glose_exacts = any(GLOSE.search(e.texte) for e in ctx.exacts())
        signification = bool(res.ok and res.fiche.signification is not None)
        glose_citee = signification and any(
            GLOSE.search(texte_par_id.get(s.extrait_id, ""))
            for s in res.fiche.signification.sources
        )
        lignes.append(
            {
                "prenom": prenom,
                "ok": res.ok,
                "raison": res.raison,
                "problemes": res.problemes,
                "historique": res.historique,
                "tentatives": res.tentatives,
                "duree_s": res.duree_s,
                "tokens_sortie": res.tokens_sortie,
                "signification": signification,
                "signification_retiree": res.signification_retiree,
                "glose_dans_les_sources": glose_exacts,
                "signification_inventee": bool(signification and not glose_citee),
                "signification_manquee": bool(res.ok and not signification and glose_exacts),
            }
        )
    n = len(lignes)
    ok = [x for x in lignes if x["ok"]]

    def moyenne(cle: str, parmi: list[dict]) -> float | None:
        return round(sum(x[cle] for x in parmi) / len(parmi), 2) if parmi else None

    refus: dict[str, int] = {}
    for x in lignes:
        if not x["ok"]:
            refus[x["raison"] or "inconnu"] = refus.get(x["raison"] or "inconnu", 0) + 1
    return {
        "fournisseur": client.fournisseur,
        "modele": client.modele,
        "temperature": getattr(client, "temperature", None),
        "prompt": PROMPT_VERSION,
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "prenoms": n,
        "fiches_ok": len(ok),
        "taux_ok": round(len(ok) / n, 3) if n else None,
        "refus": refus,
        "significations_inventees": sum(x["signification_inventee"] for x in ok),
        "fiches_premier_essai": sum(x["tentatives"] == 1 for x in ok),
        "significations_retirees": sum(x["signification_retiree"] for x in ok),
        "significations_manquees": sum(x["signification_manquee"] for x in ok),
        "essais_moyens": moyenne("tentatives", lignes),
        "duree_moyenne_s": moyenne("duree_s", lignes),
        "tokens_moyens": moyenne("tokens_sortie", ok),
        "debit_tokens_par_s": _debit(lignes),
        "lignes": lignes,
    }


def _debit(lignes: list[dict]) -> float | None:
    """Tokens générés par seconde, approximatif (le temps inclut la lecture du prompt)."""
    duree = sum(x["duree_s"] for x in lignes)
    return round(sum(x["tokens_sortie"] for x in lignes) / duree, 1) if duree > 0 else None


def _detail_refus(rapport: dict) -> list[str]:
    detail = []
    for x in rapport["lignes"]:
        if not x["ok"]:
            probleme = (x["problemes"][0] if x["problemes"] else "")[:220]
            detail.append(
                f"  - {x['prenom']} ({x['tentatives']} essai(s)) : {x['raison']} {probleme}"
            )
    return detail


def _problemes_frequents(rapport: dict, n: int = 4) -> list[str]:
    """Problèmes les plus fréquents, tous essais confondus (même ceux qui ont réussi ensuite)."""
    compteur: Counter[str] = Counter()
    for x in rapport["lignes"]:
        for h in x.get("historique", []):
            motif = re.sub(r"^essai \d+ : ", "", h).split(" : «")[0]
            compteur[re.sub(r"\d+", "N", motif)[:90]] += 1
    return [f"  - {c} × {m}" for m, c in compteur.most_common(n)]


def resume(rapport: dict) -> str:
    refus = ", ".join(f"{v} × {k}" for k, v in rapport["refus"].items()) or "aucun"
    return "\n".join(
        [
            f"Modèle : {rapport['fournisseur']} / {rapport['modele']} (prompt {rapport['prompt']})",
            f"Fiches produites : {rapport['fiches_ok']}/{rapport['prenoms']} "
            f"(taux {rapport['taux_ok']})",
            f"Refus : {refus}",
            f"Fiches au premier essai : {rapport['fiches_premier_essai']}/{rapport['prenoms']}",
            f"Significations retirées par le code : {rapport['significations_retirees']}",
            f"Significations inventées (sans glose citée) : {rapport['significations_inventees']}",
            f"Significations manquées (glose présente) : {rapport['significations_manquees']}",
            f"Essais moyens : {rapport['essais_moyens']} | durée moyenne : "
            f"{rapport['duree_moyenne_s']} s | tokens moyens : {rapport['tokens_moyens']} | "
            f"débit approx. : {rapport['debit_tokens_par_s']} tokens/s",
            *(
                ["Problèmes fréquents (tous essais) :", *_problemes_frequents(rapport)]
                if any(x.get("historique") for x in rapport["lignes"])
                else []
            ),
            *(
                ["Refusés :", *_detail_refus(rapport)]
                if rapport["fiches_ok"] < rapport["prenoms"]
                else []
            ),
        ]
    )


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Évalue un modèle sur un lot de prénoms indexés")
    p.add_argument("--prenoms", nargs="*", default=[], help="prénoms (titre exact)")
    p.add_argument("--auto", type=int, default=0, help="N prénoms choisis dans l'index")
    ajouter_arguments_modele(p)
    p.set_defaults(temperature=0.0)  # évaluation reproductible
    p.add_argument("--sortie", type=Path, default=Path("data/processed/evals"))
    args = p.parse_args(argv)
    if not args.fournisseur or not args.modele:
        p.error("--fournisseur et --modele sont obligatoires")
    con = connecter(args.db)
    prenoms = args.prenoms or choisir_prenoms(con, args.auto)
    if not prenoms:
        p.error("donner --prenoms ou --auto N")
    try:
        client = client_depuis_arguments(args)
    except (ErreurLLM, ValueError) as e:
        p.exit(2, f"Erreur : {e}\n")
    rapport = evaluer(con, client, prenoms, args.essais, Journal(args.journal))
    args.sortie.mkdir(parents=True, exist_ok=True)
    nom = re.sub(r"[^\w.-]+", "_", args.modele)
    horodatage = re.sub(r"\D", "", rapport["date"])[:14]
    chemin = args.sortie / f"{nom}_{rapport['prompt']}_{horodatage}.json"
    chemin.write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")
    print(resume(rapport))
    print(f"\nRapport : {chemin}")
    con.close()
