"""Extraction des étymologies depuis le HTML rendu du Wiktionnaire.

Le HTML contient le texte tel que le lecteur le voit : les modèles (étyl, étylp, date, siècle…)
sont déjà développés par le Wiktionnaire. C'est la voie la plus fidèle pour les étymologies.

Structure supposée (à valider sur de vraies pages avec `onomalab-wikt --format html --apercu`) :
  <h2 id="fr">Français</h2>   puis   <h3 id="Étymologie">Étymologie</h3> …   <h3>Prénom</h3>
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

from onomalab.ingest.wiktionnaire import SOURCE_ID
from onomalab.rag.extraits import Extrait

_VIDES = frozenset({"br", "img", "hr", "meta", "link", "input", "wbr", "source", "area", "col"})
_BLOCS = frozenset(
    {"p", "dd", "dt", "li", "div", "br", "tr", "dl", "ul", "ol", "table", "blockquote"}
)
_CLASSES_IGNOREES = frozenset({"mw-editsection", "reference", "mw-cite-backlink", "noprint"})
_TITRE = re.compile(r"h[1-6]")


def _propre(texte: str) -> str:
    t = re.sub(r"\[\s*modifier(?: le wikicode)?\s*\]", "", texte)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s+([.,;:)])", r"\1", t)
    return t.strip()


class _ParseurSections(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[dict] = []
        self._courante: dict | None = None
        self._niveau: int | None = None
        self._id = ""
        self._titre: list[str] = []
        self._ignore = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if self._ignore:
            if tag not in _VIDES:
                self._ignore += 1
            return
        classes = set((a.get("class") or "").split())
        if tag in {"style", "script"} or classes & _CLASSES_IGNOREES:
            if tag not in _VIDES:
                self._ignore = 1
            return
        if _TITRE.fullmatch(tag):
            self._niveau, self._id, self._titre = int(tag[1]), a.get("id") or "", []
            return
        if tag in _BLOCS:
            self.handle_data(" ")

    def handle_endtag(self, tag: str) -> None:
        if self._ignore:
            if tag not in _VIDES:
                self._ignore -= 1
            return
        if _TITRE.fullmatch(tag) and self._niveau is not None:
            self._courante = {
                "niveau": self._niveau,
                "id": self._id,
                "titre": _propre("".join(self._titre)),
                "texte": [],
            }
            self.sections.append(self._courante)
            self._niveau = None
            return
        if tag in _BLOCS:
            self.handle_data(" ")

    def handle_data(self, data: str) -> None:
        if self._ignore:
            return
        if self._niveau is not None:
            self._titre.append(data)
        elif self._courante is not None:
            self._courante["texte"].append(data)


def sections_html(html: str) -> list[dict]:
    parseur = _ParseurSections()
    parseur.feed(html)
    parseur.close()
    return [{**s, "texte": _propre("".join(s["texte"]))} for s in parseur.sections]


def extraire_depuis_html(
    titre: str,
    html: str,
    *,
    annee: int,
    pack: str = "francais",
    source_id: str = SOURCE_ID,
) -> list[Extrait]:
    """Prénom du Wiktionnaire (HTML rendu) -> un extrait par section « Étymologie » française."""
    bloc_fr: list[dict] = []
    dans_fr = False
    for s in sections_html(html):
        if s["niveau"] == 2:
            dans_fr = s["id"].lower() == "fr" or s["titre"].lower() == "français"
            continue
        if dans_fr:
            bloc_fr.append(s)
    if not any(s["titre"].lower().startswith("prénom") for s in bloc_fr):
        return []
    extraits: list[Extrait] = []
    for s in bloc_fr:
        if s["titre"].lower().startswith("étymologie") and s["texte"]:
            extraits.append(
                Extrait(
                    extrait_id=f"{source_id}:{titre}#{len(extraits) + 1}",
                    source_id=source_id,
                    pack=pack,  # type: ignore[arg-type]
                    prenom=titre,
                    texte=s["texte"],
                    livre="Wiktionnaire",
                    auteur="Contributeurs du Wiktionnaire",
                    annee=annee,
                    page=titre,
                    licence="CC BY-SA (version à confirmer)",
                    notes="texte rendu (HTML)",
                    fiable=True,
                )
            )
    return extraits
