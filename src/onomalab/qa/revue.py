"""Validation humaine : page locale, une fiche à côté de ses extraits.

`python -m onomalab.qa.revue --lot data/processed/lot/gemma-061`
Les décisions s'ajoutent à `decisions.jsonl` (la dernière l'emporte) et `validees.jsonl`
est réécrit à chaque fois. Une fiche régénérée et différente redevient « à relire ».
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import webbrowser
from datetime import UTC, datetime
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import duckdb

from onomalab.qa.divergences import divergent, par_source, resume

DECISIONS = ("validee", "rejetee")
MIN_SOURCES = 2  # pas de validation sur une source unique ; 3 et plus : bien recoupé
APPOINT = {"superprenom", "yonge-1884", "prive-web"}  # affichée, mais ne compte pas dans le minimum


def empreinte(fiche: dict) -> str:
    return hashlib.sha256(json.dumps(fiche, sort_keys=True).encode()).hexdigest()[:16]


def _lire_jsonl(chemin: Path) -> list[dict]:
    if not chemin.exists():
        return []
    return [json.loads(x) for x in chemin.read_text(encoding="utf-8").split("\n") if x.strip()]


class Revue:
    def __init__(self, lot: Path, db: Path):
        self.lot, self.db = lot, db
        self.lignes = _lire_jsonl(lot / "fiches.jsonl")
        if not self.lignes:
            raise ValueError(f"aucune fiche dans {lot / 'fiches.jsonl'}")

    def decisions(self) -> dict[str, str]:
        return {d["empreinte"]: d["decision"] for d in _lire_jsonl(self.lot / "decisions.jsonl")}

    def suivante(self) -> dict | None:
        faites = self.decisions()
        restantes = [x for x in self.lignes if empreinte(x["fiche"]) not in faites]
        # les mieux recoupées d'abord ; les fiches à source unique arrivent en dernier
        with duckdb.connect(str(self.db), read_only=True) as con:  # une seule requête
            ids = con.execute("SELECT prenom, extrait_id FROM extraits").fetchall()
        sources: dict[str, set[str]] = {}
        for prenom, i in ids:
            sources.setdefault(prenom, set()).add(i.split(":")[0])
        return max(
            restantes,
            key=lambda x: len(sources.get(x["fiche"]["prenom"], set()) - APPOINT),
            default=None,
        )

    def nb_sources(self, prenom: str) -> int:
        return len({i.split(":")[0] for i, _ in self.extraits(prenom)} - APPOINT)

    def annuler(self) -> None:
        """Retire la dernière décision : la fiche redevient « à relire »."""
        restantes = _lire_jsonl(self.lot / "decisions.jsonl")[:-1]
        (self.lot / "decisions.jsonl").write_text(
            "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in restantes), encoding="utf-8"
        )
        self._ecrire_validees()

    def _ecrire_validees(self) -> None:
        faites = self.decisions()
        (self.lot / "validees.jsonl").write_text(
            "".join(
                json.dumps(x, ensure_ascii=False) + "\n"
                for x in self.lignes
                if faites.get(empreinte(x["fiche"])) == "validee"
            ),
            encoding="utf-8",
        )

    def decider(self, cle: str, decision: str, note: str = "") -> None:
        fiche = next((x["fiche"] for x in self.lignes if empreinte(x["fiche"]) == cle), None)
        if fiche is None or decision not in DECISIONS:
            raise ValueError("décision invalide")
        if decision == "validee" and self.nb_sources(fiche["prenom"]) < MIN_SOURCES:
            raise ValueError("source unique : à recouper avant de valider")
        d = {
            "prenom": fiche["prenom"],
            "empreinte": cle,
            "decision": decision,
            "note": note.strip(),
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        with (self.lot / "decisions.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
        self._ecrire_validees()

    def extraits(self, prenom: str) -> list[tuple[str, str]]:
        with duckdb.connect(str(self.db), read_only=True) as con:
            return con.execute(
                "SELECT extrait_id, texte FROM extraits WHERE prenom = ? ORDER BY 1", [prenom]
            ).fetchall()

    def page(self, jeton: str) -> str:
        faites = self.decisions()
        vues = [faites.get(empreinte(x["fiche"])) for x in self.lignes]
        bilan = (
            f"{vues.count('validee')} validées, {vues.count('rejetee')} rejetées, "
            f"{vues.count(None)} à relire"
        )
        ligne = self.suivante()
        if ligne is None:
            corps = "<h1>Relecture terminée</h1>"
        else:
            f = ligne["fiche"]
            blocs = "".join(
                f"<h3>{titre}</h3><p>{escape(f[cle]['texte'])}</p>"
                for cle, titre in (
                    ("origine", "Origine"),
                    ("signification", "Signification"),
                    ("anecdote", "Anecdote"),
                )
                if f.get(cle)
            )
            alertes = "".join(f"<li>{escape(a)}</li>" for a in f.get("alertes", []))
            sources = "".join(
                f"<h3>{escape(i)}</h3><p>{escape(t)}</p>" for i, t in self.extraits(f["prenom"])
            )
            n = self.nb_sources(f["prenom"])
            bloque = "" if n >= MIN_SOURCES else "disabled"
            motif = (
                ""
                if n >= MIN_SOURCES
                else f" — <b>validation bloquée, il en faut {MIN_SOURCES}</b> (rejet possible)"
            )
            langues = par_source(self.extraits(f["prenom"]))
            if divergent(langues):
                motif += f"<br><b>Origines divergentes</b> — {escape(resume(langues))}"
            corps = f"""<h1>{escape(f["prenom"])}</h1><p>Sources comptées : {n}{motif}</p>
<main><section><h2>Fiche</h2><p><b>{escape(f["accroche_hook"])}</b></p>{blocs}
<ul>{alertes}</ul></section><section><h2>Sources</h2>{sources}</section></main>
<form method="post"><input type="hidden" name="jeton" value="{jeton}">
<input type="hidden" name="cle" value="{empreinte(f)}">
<input name="note" placeholder="Pourquoi ? (facultatif)">
<button name="decision" value="validee" {bloque}>Valider</button>
<button name="decision" value="rejetee">Rejeter</button></form>"""
        corps += f"""<form method="post"><input type="hidden" name="jeton" value="{jeton}">
<button name="decision" value="annuler">Annuler la dernière décision</button></form>"""
        return f"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Relecture OnomaLab</title><style>
:root{{color-scheme:light dark}}
body{{font:1.05rem/1.5 system-ui,sans-serif;max-width:70rem;margin:auto;padding:1rem}}
main{{display:flex;flex-wrap:wrap;gap:2rem}} section{{flex:1 1 20rem}}
input{{width:100%;padding:.5rem;margin:1rem 0}} button{{padding:.6rem 2rem;margin-right:1rem}}
</style><p>{bilan}</p>{corps}</html>"""


def creer_serveur(revue: Revue, port: int = 8765) -> HTTPServer:
    jeton = secrets.token_hex(16)  # empêche une autre page web de poster une décision

    class Gestionnaire(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/":
                self.send_error(404)
                return
            contenu = revue.page(jeton).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(contenu)))
            self.end_headers()
            self.wfile.write(contenu)

        def do_POST(self) -> None:
            corps = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
            champs = {k: v[0] for k, v in parse_qs(corps).items()}
            if champs.get("jeton") != jeton:
                self.send_error(403)
                return
            try:
                if champs.get("decision") == "annuler":
                    revue.annuler()
                else:
                    revue.decider(
                        champs.get("cle", ""),
                        champs.get("decision", ""),
                        champs.get("note", ""),
                    )
            except ValueError:
                self.send_error(400)
                return
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

        def log_message(self, *args) -> None:
            pass

    return HTTPServer(("127.0.0.1", port), Gestionnaire)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Relecture humaine des fiches d'un lot")
    p.add_argument("--lot", type=Path, required=True)
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    p.add_argument("--port", type=int, default=8765)
    args = p.parse_args(argv)
    try:
        serveur = creer_serveur(Revue(args.lot, args.db), args.port)
    except (ValueError, OSError) as e:
        p.exit(2, f"Erreur : {e}\n")
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Relecture sur {url} (Ctrl+C pour arrêter)")
    webbrowser.open(url)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
