"""Extraction des étymologies de prénoms depuis le Wiktionnaire (wikitext).

ATTENTION : ce parseur repose sur la structure habituelle du Wiktionnaire français, écrite de
mémoire, pas sur un échantillon réel :
  == {{langue|fr}} ==
  === {{S|étymologie}} ===      (texte de l'étymologie)
  === {{S|prénom|fr}} ===       (type de mot = prénom)
Il doit être validé sur de vrais échantillons avant toute indexation :
  python scripts/telecharger_echantillons_wiktionnaire.py
  onomalab-wikt --source data/raw/wiktionnaire_echantillons --apercu
Les modèles (`{{...}}`) non rendus sont listés dans `notes` de chaque extrait.
"""

from __future__ import annotations

import argparse
import bz2
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

from onomalab.console import utf8_stdout
from onomalab.rag.extraits import Extrait, indexer_extraits
from onomalab.schema.pack import load_pack

TYPES_PRENOM = frozenset({"prénom"})
# Modèles qui ne portent aucun contenu utile : les ignorer ne rend pas le texte douteux.
# Tout autre modèle ignoré (étylp, date, siècle…) peut avoir contenu du texte : extrait non fiable.
MODELES_SANS_CONTENU = frozenset(
    {"pron", "ébauche-étym", "ébauche", "refnec", "réf", "source", "clé de tri"}
)
SOURCE_ID = "wiktionnaire-fr"

LANGUES = {
    "la": "latin",
    "grc": "grec ancien",
    "el": "grec",
    "he": "hébreu",
    "arc": "araméen",
    "ar": "arabe",
    "fa": "persan",
    "tr": "turc",
    "de": "allemand",
    "en": "anglais",
    "it": "italien",
    "es": "espagnol",
    "frk": "francique",
    "gem": "germanique",
    "gmh": "moyen haut allemand",
    "goh": "vieux haut allemand",
    "ang": "vieil anglais",
    "non": "vieux norrois",
    "xno": "anglo-normand",
    "fro": "ancien français",
    "br": "breton",
    "cel": "celtique",
    "ga": "irlandais",
    "cy": "gallois",
    "ine": "indo-européen",
    "sa": "sanskrit",
    "ber": "berbère",
    "kab": "kabyle",
}

_RE_LANGUE = re.compile(r"^==\s*\{\{langue\|([^}|]+)[^}]*\}\}\s*==\s*$")
_RE_SECTION = re.compile(r"^={3,}\s*\{\{S\|([^|}]+)(?:\|[^}]*)?\}\}\s*=+\s*$")
_RE_TITRE = re.compile(r"^=+.*=+\s*$")
_RE_MODELE = re.compile(r"\{\{([^{}]*)\}\}")
_RE_LIEN = re.compile(r"\[\[([^\]\[|]*\|)?([^\]\[]*)\]\]")
_RE_LIEN_EXT = re.compile(r"\[https?://\S+\s+([^\]]+)\]")


def _rendre_modele(contenu: str, ignores: list[str]) -> str:
    parties = [p.strip() for p in contenu.split("|")]
    nom = parties[0].lower()
    positionnels = [p for p in parties[1:] if "=" not in p]
    nommes = {
        k.strip(): v.strip() for k, _, v in (p.partition("=") for p in parties[1:] if "=" in p)
    }
    if nom == "étyl":
        langue = LANGUES.get(positionnels[0], positionnels[0]) if positionnels else ""
        rendu = " ".join(x for x in (langue, nommes.get("mot", "")) if x)
        if nommes.get("sens"):
            rendu += f" (« {nommes['sens']} »)"
        return rendu
    if nom == "lien":
        return nommes.get("dif") or (positionnels[0] if positionnels else "")
    if nom in {"w", "wp"}:
        return (
            positionnels[1] if len(positionnels) > 1 else (positionnels[0] if positionnels else "")
        )
    if nom not in ignores:
        ignores.append(nom)
    return ""


def nettoyer_wikitext(texte: str) -> tuple[str, list[str]]:
    """Wikitext -> texte lisible. Retourne (texte, noms des modèles non rendus)."""
    ignores: list[str] = []
    t = re.sub(r"<!--.*?-->", "", texte, flags=re.S)
    t = re.sub(r"<ref[^>]*/>", "", t)
    t = re.sub(r"<ref[^>]*>.*?</ref>", "", t, flags=re.S)
    for _ in range(10):
        nouveau = _RE_MODELE.sub(lambda m: _rendre_modele(m.group(1), ignores), t)
        if nouveau == t:
            break
        t = nouveau

    def _lien(m: re.Match[str]) -> str:
        cible = (m.group(1) or "").rstrip("|")
        if cible.lower().startswith(("catégorie:", "fichier:", "file:", "category:")):
            return ""
        return m.group(2)

    t = _RE_LIEN.sub(_lien, t)
    t = _RE_LIEN_EXT.sub(r"\1", t)
    t = t.replace("'''", "").replace("''", "")
    lignes = [re.sub(r"^[:*#]+\s*", "", ligne).strip() for ligne in t.splitlines()]
    t = " ".join(ligne for ligne in lignes if ligne)
    t = re.sub(r"\(\s*\)", "", t)
    t = re.sub(r"\s+([.,;:)])", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t, ignores


def _sections(wikitext: str, langue: str) -> list[tuple[str, str]]:
    """[(type de section, texte brut)] pour une langue donnée."""
    resultat: list[tuple[str, str]] = []
    langue_courante: str | None = None
    type_courant: str | None = None
    tampon: list[str] = []

    def _fermer() -> None:
        nonlocal tampon
        if langue_courante == langue and type_courant is not None:
            resultat.append((type_courant, "\n".join(tampon)))
        tampon = []

    for ligne in wikitext.splitlines():
        m_langue = _RE_LANGUE.match(ligne)
        if m_langue:
            _fermer()
            langue_courante, type_courant = m_langue.group(1).strip(), None
            continue
        m_section = _RE_SECTION.match(ligne)
        if m_section:
            _fermer()
            type_courant = m_section.group(1).strip().lower()
            continue
        if _RE_TITRE.match(ligne):
            _fermer()
            type_courant = None
            continue
        if type_courant is not None:
            tampon.append(ligne)
    _fermer()
    return resultat


def extraire_extraits(
    titre: str,
    wikitext: str,
    *,
    annee: int,
    pack: str = "francais",
    source_id: str = SOURCE_ID,
    langue: str = "fr",
) -> list[Extrait]:
    """Une entrée prénom du Wiktionnaire -> un extrait par section « étymologie »."""
    sections = _sections(wikitext, langue)
    if not any(t in TYPES_PRENOM for t, _ in sections):
        return []
    extraits: list[Extrait] = []
    for type_section, brut in sections:
        if type_section not in {"étymologie", "etymologie"}:
            continue
        texte, ignores = nettoyer_wikitext(brut)
        if not texte:
            continue
        notes = f"modèles non rendus : {', '.join(ignores)}" if ignores else ""
        fiable = all(n in MODELES_SANS_CONTENU for n in ignores)
        extraits.append(
            Extrait(
                extrait_id=f"{source_id}:{titre}#{len(extraits) + 1}",
                source_id=source_id,
                pack=pack,  # type: ignore[arg-type]
                prenom=titre,
                texte=texte,
                livre="Wiktionnaire",
                auteur="Contributeurs du Wiktionnaire",
                annee=annee,
                page=titre,
                licence="CC BY-SA 4.0",
                notes=notes,
                fiable=fiable,
            )
        )
    return extraits


def iterer_dump(chemin: str | Path) -> Iterator[tuple[str, str]]:
    """Parcourt un dump XML MediaWiki (.xml ou .xml.bz2) : (titre, wikitext), espace principal."""
    chemin = Path(chemin)
    ouvrir = bz2.open if chemin.suffix == ".bz2" else open
    with ouvrir(chemin, "rb") as f:
        for _, elem in ET.iterparse(f, events=("end",)):
            if elem.tag.rsplit("}", 1)[-1] != "page":
                continue
            champs = {c.tag.rsplit("}", 1)[-1]: c for c in elem}
            ns = champs.get("ns")
            if ns is not None and (ns.text or "").strip() == "0":
                titre = (champs["title"].text or "").strip()
                rev = champs.get("revision")
                texte = ""
                if rev is not None:
                    for c in rev:
                        if c.tag.rsplit("}", 1)[-1] == "text":
                            texte = c.text or ""
                yield titre, texte
            elem.clear()


def iterer_echantillons(
    dossier: str | Path, extension: str = "wikitext"
) -> Iterator[tuple[str, str]]:
    for f in sorted(Path(dossier).glob(f"*.{extension}")):
        yield f.stem, f.read_text(encoding="utf-8-sig")


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    p = argparse.ArgumentParser(description="Extrait les étymologies de prénoms du Wiktionnaire")
    p.add_argument(
        "--source", required=True, type=Path, help="dump .xml/.xml.bz2 ou dossier *.wikitext"
    )
    p.add_argument(
        "--format",
        choices=["wikitext", "html"],
        default="wikitext",
        help="html : pages rendues (*.html), fidèles ; wikitext : dump ou pages brutes",
    )
    p.add_argument("--apercu", action="store_true", help="affiche le résultat sans indexer")
    p.add_argument(
        "--resume",
        action="store_true",
        help="aperçu sans le détail des extraits (implique --apercu)",
    )
    p.add_argument(
        "--rapport",
        type=Path,
        help="écrit le rapport dans ce fichier (UTF-8) au lieu de l'afficher : évite les "
        "problèmes d'encodage de PowerShell",
    )
    p.add_argument("--annee", type=int, default=2026, help="année du dump (citation)")
    p.add_argument("--db", type=Path, default=Path("data/processed/onomalab.duckdb"))
    p.add_argument("--packs-dir", type=Path, default=Path("packs"))
    p.add_argument("--limite", type=int, default=0, help="arrêt après N extraits (0 = tout)")
    args = p.parse_args(argv)

    from onomalab.ingest.wiktionnaire_html import extraire_depuis_html

    if args.format == "html":
        flux = iterer_echantillons(args.source, "html")
        extraire = extraire_depuis_html
    else:
        flux = (
            iterer_echantillons(args.source) if args.source.is_dir() else iterer_dump(args.source)
        )
        extraire = extraire_extraits
    extraits: list[Extrait] = []
    sans_extrait: list[str] = []
    pages = 0
    for titre, contenu in flux:
        pages += 1
        trouves = extraire(titre, contenu, annee=args.annee)
        if not trouves:
            sans_extrait.append(titre)
        extraits.extend(trouves)
        if args.limite and len(extraits) >= args.limite:
            break

    glose = re.compile(r"«[^»]{2,}»")
    non_fiables = sum(1 for e in extraits if not e.fiable)
    sans_glose = [e.page or e.prenom for e in extraits if not glose.search(e.texte)]
    courts = sum(1 for e in extraits if len(e.texte) < 80)
    incertains = sum(1 for e in extraits if "incertitude" in e.notes)

    lignes: list[str] = [
        f"Pages lues : {pages} | extraits : {len(extraits)} | non fiables : {non_fiables}",
        f"Avec glose « … » : {len(extraits) - len(sans_glose)} | courts (< 80 car.) : {courts} | "
        f"incertains : {incertains}",
    ]
    apercu = args.apercu or args.resume
    if apercu:
        lignes.append(
            f"Pages sans extrait prénom ({len(sans_extrait)}) : {', '.join(sans_extrait)}"
        )
        lignes.append(f"Extraits sans glose ({len(sans_glose)}) : {', '.join(sans_glose)}")
        if not args.resume:
            for e in extraits:
                marque = "" if e.fiable else " [NON FIABLE, ne sera pas indexé]"
                lignes.append(f"\n[{e.extrait_id}]{marque} {e.texte}")
                if e.notes:
                    lignes.append(f"   ({e.notes})")
    else:
        from onomalab.ingest.insee import connecter

        pack_cfg = load_pack(args.packs_dir / "francais" / "pack.yaml")
        args.db.parent.mkdir(parents=True, exist_ok=True)
        con = connecter(args.db)
        n = indexer_extraits(con, extraits, pack_cfg)
        lignes.append(
            f"{n} extraits indexés dans {args.db} ({non_fiables} écartés car non fiables)"
        )
        con.close()

    texte = "\n".join(lignes)
    if args.rapport:
        args.rapport.parent.mkdir(parents=True, exist_ok=True)
        args.rapport.write_text(texte + "\n", encoding="utf-8")
        print(f"Rapport écrit dans {args.rapport}")
    else:
        print(texte)
