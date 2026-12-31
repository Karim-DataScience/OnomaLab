"""Recherche web d'appoint : SearXNG trouve les pages, Crawl4AI les lit.

  python -m onomalab.ingest.web --limite 5
Un site qui refuse les robots (robots.txt) ou réserve la fouille de textes (TDMRep) est
ignoré, sans contournement. Tout va dans une seule source privée d'appoint, `prive-web`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from onomalab.console import utf8_stdout
from onomalab.ingest.insee import connecter
from onomalab.rag.extraits import Extrait, indexer_extraits
from onomalab.schema.pack import load_pack

AGENT = "OnomaLabBot/0.17 (recherche academique; https://github.com/Karim-DataScience/OnomaLab)"
INDICE = re.compile(r"(?i)origine|étymolog|signifi|vient d|dérivé|hébreu|latin|grec|arabe|germani")
_ROBOTS: dict[str, tuple[RobotFileParser, bool]] = {}


def _lire(url: str) -> str:
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def site_autorise(url: str) -> bool:
    """robots.txt et /.well-known/tdmrep.json, lus une fois par site."""
    p = urlparse(url)
    racine = f"{p.scheme}://{p.netloc}"
    if racine not in _ROBOTS:
        robots = RobotFileParser(urljoin(racine, "/robots.txt"))
        reserve = False
        try:
            robots.read()
        except OSError:
            robots.disallow_all = True  # dans le doute, on ne lit pas
        try:
            reserve = any(
                x.get("tdm-reservation") == 1
                for x in json.loads(_lire(racine + "/.well-known/tdmrep.json"))
            )
        except (OSError, ValueError, AttributeError):
            pass
        _ROBOTS[racine] = robots, reserve
    robots, reserve = _ROBOTS[racine]
    return not reserve and robots.can_fetch(AGENT, url)


def page_reservee(entetes: dict, html: str) -> bool:
    if any(k.lower() == "tdm-reservation" and str(v).strip() == "1" for k, v in entetes.items()):
        return True
    return any(
        "tdm-reservation" in balise and re.search(r"""content\s*=\s*["']?1""", balise)
        for balise in re.findall(r"<meta[^>]*>", html, re.I)
    )


def passages(markdown: str, prenom: str, maximum: int = 500) -> str:
    """Paragraphes qui citent le prénom et parlent d'origine."""
    nom = re.compile(rf"(?<![\w-]){re.escape(prenom)}(?![\w-])", re.I)
    texte = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", markdown)
    gardes = [
        " ".join(b.split()).lstrip("#*- ")
        for b in texte.split("\n\n")
        if nom.search(b) and INDICE.search(b) and len(b) > 60
    ]
    return " ".join(dict.fromkeys(gardes))[:maximum]


def chercher(searxng: str, prenom: str, nombre: int = 5) -> list[str]:
    params = urlencode({"q": f"prénom {prenom} origine signification", "format": "json"})
    resultats = json.loads(_lire(f"{searxng.rstrip('/')}/search?{params}"))["results"]
    urls = [r["url"] for r in resultats if "wiki" not in urlparse(r["url"]).netloc]
    return urls[:nombre]


async def collecter(searxng: str, prenoms: list[str], dossier: Path) -> None:
    from crawl4ai import AsyncWebCrawler, BrowserConfig  # pip install crawl4ai

    dossier.mkdir(parents=True, exist_ok=True)
    async with AsyncWebCrawler(config=BrowserConfig(user_agent=AGENT, verbose=False)) as robot:
        for prenom in prenoms:
            fichier = dossier / f"{prenom}.json"
            if fichier.exists():
                continue
            pages = []
            for url in chercher(searxng, prenom):
                if not site_autorise(url):
                    print(f"  refusé par le site : {urlparse(url).netloc}")
                    continue
                r = await robot.arun(url=url)
                if not r.success or page_reservee(r.response_headers or {}, r.html or ""):
                    continue
                texte = passages(str(r.markdown), prenom)
                if texte:
                    pages.append({"url": url, "texte": texte})
                await asyncio.sleep(2)
            fichier.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
            print(f"{prenom} : {len(pages)} page(s) utile(s)")


def extraits_du_dossier(dossier: Path, annee: int) -> list[Extrait]:
    resultat = []
    for f in sorted(dossier.glob("*.json")):
        pages = json.loads(f.read_text(encoding="utf-8"))[:3]
        if not pages:
            continue
        sites = ", ".join(urlparse(p["url"]).netloc for p in pages)
        resultat.append(
            Extrait(
                extrait_id=f"prive-web:{f.stem}#1",
                source_id="prive-web",
                pack="francais",
                prenom=f.stem,
                texte=" […] ".join(p["texte"] for p in pages)[:1200],
                livre="Pages web (appoint)",
                auteur=sites,
                annee=annee,
                page=" ".join(p["url"] for p in pages),
                licence="protégé : usage privé",
            )
        )
    return resultat


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Recherche web d'appoint")
    p.add_argument("--searxng", default="http://localhost:8888")
    p.add_argument("--liste", type=Path, default=Path("data/processed/selection_francais.txt"))
    p.add_argument("--prenom", nargs="+")
    p.add_argument("--limite", type=int, default=0)
    p.add_argument("--indexer", action="store_true")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)
    dossier = Path("data/raw/web")
    if args.indexer:
        con = connecter(args.db)
        extraits = extraits_du_dossier(dossier, time.localtime().tm_year)
        n = indexer_extraits(con, extraits, load_pack("packs/francais/pack.yaml"))
        print(f"{n} extraits indexés")
        con.close()
        return
    noms = args.prenom or [
        x.strip() for x in args.liste.read_text(encoding="utf-8-sig").split("\n") if x.strip()
    ]
    asyncio.run(collecter(args.searxng, noms[: args.limite or None], dossier))


if __name__ == "__main__":
    main()
