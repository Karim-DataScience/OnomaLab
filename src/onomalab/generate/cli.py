"""Commande `onomalab-fiche` : génère des fiches avec le fournisseur de modèle de ton choix."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from onomalab.console import utf8_stdout
from onomalab.generate.contexte import construire_contexte
from onomalab.generate.llm import MODES_JSON, ClientLLM, ErreurLLM, creer_client
from onomalab.generate.lot import executer_lot
from onomalab.generate.pipeline import Journal, construire_messages, produire_fiche
from onomalab.ingest.insee import connecter


class AvecRaisonnement:
    """Ajoute le jeton de Gemma 4 ; le modèle est renommé pour ne pas mélanger les lots."""

    def __init__(self, client: ClientLLM):
        self.client = client
        self.modele = f"{client.modele}+think"

    def generer(self, messages: list[dict[str, str]], schema: dict | None = None) -> str:
        premier = dict(messages[0], content="<|think|>\n" + messages[0]["content"])
        return self.client.generer([premier, *messages[1:]], schema)

    def __getattr__(self, nom: str):
        return getattr(self.client, nom)


def ajouter_arguments_modele(p: argparse.ArgumentParser) -> None:
    """Arguments communs à `onomalab-fiche` et `onomalab-eval`."""
    p.add_argument("--fournisseur", choices=["ollama", "lmstudio", "openai", "compatible"])
    p.add_argument("--modele", help="nom du modèle (voir --lister)")
    p.add_argument("--url", help="URL du serveur (défauts : Ollama 11434, LM Studio 1234, OpenAI)")
    p.add_argument("--mode-json", choices=MODES_JSON, help="contrainte JSON demandée au serveur")
    p.add_argument("--cle-env", default="OPENAI_API_KEY", help="variable d'environnement de la clé")
    p.add_argument(
        "--max-tokens", type=int, default=None, help="plafond de tokens générés par appel"
    )
    p.add_argument(
        "--sans-raisonnement",
        action="store_true",
        help="désactive le raisonnement (Ollama seulement)",
    )
    p.add_argument(
        "--raisonnement",
        action="store_true",
        help="Gemma 4 : active le raisonnement (jeton <|think|> dans le prompt système)",
    )
    p.add_argument("--delai", type=float, default=300.0, help="délai maximal par appel (secondes)")
    p.add_argument("--temperature", type=float, default=0.2, help="0 = le plus reproductible")
    p.add_argument("--essais", type=int, default=3)
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    p.add_argument("--journal", type=Path, default=Path("data/processed/runs/runs.jsonl"))


def client_depuis_arguments(args: argparse.Namespace) -> ClientLLM:
    client = creer_client(
        args.fournisseur,
        args.modele or "?",
        args.url,
        args.mode_json,
        args.cle_env,
        args.delai,
        args.max_tokens,
        args.sans_raisonnement,
        args.temperature,
    )
    return AvecRaisonnement(client) if args.raisonnement else client


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Génère des fiches prénoms sourcées")
    p.add_argument("--prenom", nargs="*", default=[], help="un ou plusieurs prénoms (titre exact)")
    ajouter_arguments_modele(p)
    p.add_argument(
        "--tous",
        action="store_true",
        help="mode lot : tous les prénoms indexés, dans <sortie>/fiches.jsonl, avec reprise",
    )
    p.add_argument("--lister", action="store_true", help="liste les modèles du fournisseur")
    p.add_argument(
        "--dry-run", action="store_true", help="affiche le prompt sans appeler le modèle"
    )
    p.add_argument("--sortie", type=Path, default=Path("data/processed/fiches"))
    args = p.parse_args(argv)

    if args.dry_run:
        con = connecter(args.db)
        for prenom in args.prenom:
            ctx = construire_contexte(con, prenom)
            print(f"=== {prenom} (genre : {ctx.genre}, extraits : {len(ctx.extraits)}) ===")
            for m in construire_messages(ctx):
                print(f"[{m['role']}]\n{m['content']}\n")
        con.close()
        return

    if not args.fournisseur or (not args.modele and not args.lister):
        p.error("--fournisseur et --modele sont obligatoires (ou --lister)")
    try:
        client = client_depuis_arguments(args)
        if args.lister:
            for nom in client.lister_modeles():
                print(nom)
            return
    except (ErreurLLM, ValueError) as e:
        p.exit(2, f"Erreur : {e}\n")

    con = connecter(args.db)
    args.sortie.mkdir(parents=True, exist_ok=True)
    journal = Journal(args.journal)
    if args.tous:
        try:
            bilan = executer_lot(con, client, args.sortie, args.essais, journal)
        except ValueError as e:
            p.exit(2, f"Erreur : {e}\n")
        print(
            f"\n{bilan['ecrites']} écrites, {bilan['refusees']} refusées, "
            f"{bilan['deja']} déjà présentes dans {args.sortie / 'fiches.jsonl'}"
        )
        con.close()
        return
    ok = 0
    for prenom in args.prenom:
        res = produire_fiche(con, prenom, client, essais=args.essais, journal=journal)
        if res.ok:
            ok += 1
            (args.sortie / f"{prenom}.json").write_text(
                res.fiche.model_dump_json(indent=1, exclude_none=True), encoding="utf-8"
            )
            alertes = f" | alertes : {'; '.join(res.fiche.alertes)}" if res.fiche.alertes else ""
            print(
                f"OK   {prenom} ({res.tentatives} essai(s), {res.duree_s} s, "
                f"{res.tokens_sortie} tokens){alertes}"
            )
        else:
            detail = res.raison or ""
            if res.problemes:
                detail += " : " + " | ".join(res.problemes)
            print(f"REFUSÉ {prenom} ({res.tentatives} essai(s)) {detail}")
    print(f"\n{ok}/{len(args.prenom)} fiches écrites dans {args.sortie}")
    print(json.dumps({"journal": str(args.journal)}, ensure_ascii=False))
    con.close()
