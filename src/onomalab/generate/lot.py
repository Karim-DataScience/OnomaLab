"""Mode lot : toutes les fiches dans un `fiches.jsonl`, écrit au fil de l'eau, avec reprise.

Une ligne = {"modele", "prompt", "fiche"}. Les prénoms déjà écrits sont sautés ; les refus
sont retentés au lancement suivant (leur détail est dans le journal).
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from onomalab.generate.llm import ClientLLM
from onomalab.generate.pipeline import PROMPT_VERSION, Journal, produire_fiche


def prenoms_indexes(con: duckdb.DuckDBPyConnection, pack: str = "francais") -> list[str]:
    lignes = con.execute(
        "SELECT DISTINCT prenom FROM extraits WHERE pack = ? ORDER BY prenom", [pack]
    ).fetchall()
    return [x[0] for x in lignes]


def deja_ecrits(chemin: Path, modele: str) -> set[str]:
    """Prénoms présents dans le fichier. Refuse de mélanger deux modèles ou deux prompts."""
    if not chemin.exists():
        return set()
    faits, valides = set(), []
    lignes = chemin.read_text(encoding="utf-8").split("\n")
    for numero, ligne in enumerate(lignes, 1):
        if not ligne.strip():
            continue
        try:
            e = json.loads(ligne)
        except json.JSONDecodeError:
            if any(x.strip() for x in lignes[numero:]):
                raise ValueError(f"{chemin} : ligne {numero} illisible") from None
            break  # dernière ligne coupée par une interruption : elle sera régénérée
        if (e["modele"], e["prompt"]) != (modele, PROMPT_VERSION):
            raise ValueError(
                f"{chemin} contient des fiches de {e['modele']} ({e['prompt']}) : "
                "choisir un autre dossier avec --sortie"
            )
        faits.add(e["fiche"]["prenom"])
        valides.append(ligne + "\n")
    chemin.write_text("".join(valides), encoding="utf-8")
    return faits


def executer_lot(
    con: duckdb.DuckDBPyConnection,
    client: ClientLLM,
    sortie: Path,
    essais: int = 3,
    journal: Journal | None = None,
) -> dict[str, int]:
    sortie.mkdir(parents=True, exist_ok=True)
    chemin = sortie / "fiches.jsonl"
    faits = deja_ecrits(chemin, client.modele)
    tous = prenoms_indexes(con)
    restants = [p for p in tous if p not in faits]
    bilan = {"deja": len(tous) - len(restants), "ecrites": 0, "refusees": 0}
    for i, prenom in enumerate(restants, 1):
        res = produire_fiche(con, prenom, client, essais=essais, journal=journal)
        if res.raison == "fournisseur en erreur":
            print(f"ARRÊT à {prenom} : {' | '.join(res.problemes)[:300]}")
            break
        if res.ok:
            bilan["ecrites"] += 1
            enregistrement = {
                "modele": client.modele,
                "prompt": PROMPT_VERSION,
                "fiche": res.fiche.model_dump(mode="json", exclude_none=True),
            }
            with chemin.open("a", encoding="utf-8") as f:
                f.write(json.dumps(enregistrement, ensure_ascii=False) + "\n")
        else:
            bilan["refusees"] += 1
        print(f"{i}/{len(restants)} {'OK    ' if res.ok else 'REFUSÉ'} {prenom} {res.raison or ''}")
    return bilan
