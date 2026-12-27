"""Un dictionnaire de prénoms en PDF (avec couche texte) -> un extrait par article.

  python -m onomalab.ingest.livre livre.pdf --id ferriere-1898 --titre "..." --auteur "..." \\
      --annee 1898 --apercu
Un article commence par un prénom connu en début de ligne, suivi d'une ponctuation.
Le découpage dépend de la mise en page : toujours contrôler l'aperçu avant d'indexer.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from onomalab.console import utf8_stdout
from onomalab.ingest.insee import connecter
from onomalab.normalize import normalize_name
from onomalab.rag.extraits import Extrait, indexer_extraits
from onomalab.schema.pack import load_pack

# suivie d'une ponctuation, d'un genre (♂, ♀, m., f.) ou seule sur sa ligne
VEDETTE = re.compile(r"^\s*([A-ZÀ-ÖØ-Þ][\wÀ-ÿ'-]+)(?:\s*[,.:;(—–♂♀]|\s+[mf]\.|\s*$)")

# « Agnès, grec… » : un article d'un prénom hors liste commence, l'article courant s'arrête
AUTRE_ARTICLE = re.compile(
    r"^\s*[A-ZÀ-ÖØ-Þ][\wÀ-ÿ'-]+\s*[,.]\s*(?:(?:ancien|vieux|bas)\s+)?"
    r"(?:haut |latin|grec|hébreu|allem|gothique|anglo|franc|german|celt|arabe|scandinave)"
)

# Profils : quand un livre a des vedettes régulières, elles seules coupent les articles.
# hanks : « Adam (m.) … » ; les renvois en capitales font partie du texte.
# tanet : bandeau « i Adrien » seul sur sa ligne (icône mal reconnue), deux colonnes
PROFILS = {
    "hanks": re.compile(r"^\s*([A-ZÀ-ÖØ-Þ][\wÀ-ÿ'-]+)\s*\([mf]\."),
    "tanet": re.compile(r"^\s*(?:(?:[^\w\s]|[iîïÎjlI1ÂÀ])\s*)?([A-ZÀ-ÖØ-Þ][\wÀ-ÿ'-]{2,})\s*$"),
}
# la rubrique s'arrête à la puce suivante (souvent reconnue « ou ‘)
ETYMOLOGIE = re.compile(r"(?i:[ée]tymologie)\s+(.*?)(?=\s*[•«‘]\s*[A-ZÉ]{2}|\s*[•‘]|$)")


def lire_pdf(chemin: Path, colonnes: int = 1, tolerance: float = 3) -> list[str]:
    import pdfplumber  # pip install pdfplumber

    with pdfplumber.open(chemin) as pdf:
        pages = []
        for page in pdf.pages:
            x0, haut, x1, bas = page.bbox
            largeur = (x1 - x0) / colonnes
            zones = [
                page.crop((x0 + i * largeur, haut, x0 + (i + 1) * largeur, bas))
                for i in range(colonnes)
            ]
            pages.append("\n".join(z.extract_text(x_tolerance=tolerance) or "" for z in zones))
        return pages


def fusionner(articles: list[tuple[str, int, str]]) -> list[tuple[str, int, str]]:
    """Un seul extrait par prénom, pour qu'un livre ne remplisse pas tout le contexte."""
    par_nom: dict[str, tuple[int, list[str]]] = {}
    for prenom, page, texte in articles:
        par_nom.setdefault(prenom, (page, []))[1].append(texte)
    return [(nom, page, " ".join(textes)[:1200]) for nom, (page, textes) in par_nom.items()]


def decouper(
    pages: list[str],
    noms: dict[str, str],
    debut: int = 1,
    fin: int | None = None,
    profil: str | None = None,
) -> list[tuple[str, int, str]]:
    """[(prénom, page du PDF, texte)]. `noms` : forme normalisée -> forme affichée."""
    articles: list[tuple[str, int, list[str]]] = []
    courant: list[str] | None = None
    for numero, page in enumerate(pages[debut - 1 : fin], debut):
        for ligne in page.split("\n"):
            m = PROFILS.get(profil, VEDETTE).match(ligne)
            mot = m.group(1) if m else ""
            if profil == "tanet" and (mot.isupper() or ligne.strip().isdigit()):
                continue  # titre courant et numéro de page
            prenom = noms.get(normalize_name(mot)) if mot else None
            if prenom:
                courant = [ligne]
                articles.append((prenom, numero, courant))
            elif (profil and mot) or (
                not profil and ((mot.isupper() and len(mot) > 2) or AUTRE_ARTICLE.match(ligne))
            ):
                courant = None  # vedette d'un autre article
            elif courant is not None:
                courant.append(ligne)
    resultat = []
    for prenom, numero, lignes in articles:
        texte = re.sub(r"(\w)[-¬]\s*\n(\w)", r"\1\2", "\n".join(lignes))
        texte = " ".join(texte.replace("¬ ", "").split())
        if profil == "tanet":
            m = ETYMOLOGIE.search(texte)
            if not m:
                continue
            texte = f"Étymologie : {m.group(1)}"
        resultat.append((prenom, numero, texte[:1200]))
    return resultat


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Extrait les articles d'un dictionnaire de prénoms")
    p.add_argument("pdf", type=Path)
    p.add_argument("--id", required=True, help="identifiant déclaré dans pack.yaml")
    p.add_argument("--titre", required=True)
    p.add_argument("--auteur", required=True)
    p.add_argument("--annee", type=int, required=True)
    p.add_argument("--liste", type=Path, default=Path("data/processed/selection_francais.txt"))
    p.add_argument("--debut", type=int, default=1, help="première page du PDF à lire")
    p.add_argument("--fin", type=int, help="dernière page du PDF à lire")
    p.add_argument("--colonnes", type=int, default=1, choices=[1, 2])
    p.add_argument("--tolerance", type=float, default=3, help="baisser si les mots sont collés")
    p.add_argument("--profil", choices=PROFILS, help="mise en page connue")
    p.add_argument("--apercu", action="store_true")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    args = p.parse_args(argv)

    lignes = args.liste.read_text(encoding="utf-8-sig").split("\n")
    noms = {normalize_name(x): x.strip() for x in lignes if x.strip()}
    extraits = [
        Extrait(
            extrait_id=f"{args.id}:{prenom}#{i}",
            source_id=args.id,
            pack="francais",
            prenom=prenom,
            texte=texte,
            livre=args.titre,
            auteur=args.auteur,
            annee=args.annee,
            page=f"PDF p. {page}",
            licence=(
                "protégé : usage privé"
                if args.id.startswith("prive-")
                else "domaine public (à vérifier)"
            ),
        )
        for i, (prenom, page, texte) in enumerate(
            fusionner(
                decouper(
                    lire_pdf(args.pdf, args.colonnes, args.tolerance),
                    noms,
                    args.debut,
                    args.fin,
                    args.profil,
                )
            ),
            1,
        )
    ]
    if args.apercu:
        for e in extraits[:15]:
            print(f"\n[{e.extrait_id}, {e.page}] {e.texte[:300]}")
        print(f"\n{len(extraits)} articles, {len({e.prenom for e in extraits})} prénoms")
        return
    con = connecter(args.db)
    n = indexer_extraits(con, extraits, load_pack("packs/francais/pack.yaml"))
    print(f"{n} extraits indexés")
    con.close()


if __name__ == "__main__":
    main()
