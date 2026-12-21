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
_PARAGRAPHES = frozenset({"p", "dd", "dt", "li"})
_TITRE = re.compile(r"h[1-6]")
_ETIQUETTE = re.compile(r"^\(([^()]{1,60})\)\s*")
# Une parenthèse de début de paragraphe est une DATE (« (Xe siècle) », « (c. 1140) »,
# « (Siècle à préciser) ») ou une ÉTIQUETTE d'entrée (« (Prénom) », « (Île) », « (Nom propre 2) »).
# Un chiffre seul (« Nom propre 2 ») n'est pas une date : il faut une année ou un siècle.
_DATE = re.compile(
    r"\d{3,4}|\b[IVXLC]+(?:e|er|ᵉ)\b|siècle|millénaire|\bvers\b|\bc\.|préciser|quart|\bav\.|\bap\.",
    re.IGNORECASE,
)
_MARQUEURS_INCERTITUDE = (
    "étymologie obscure",
    "origine obscure",
    "d'origine obscure",
    "d’origine obscure",
    "à préciser ou à vérifier",
    "à vérifier",
    "réf. nécessaire",
    "probablement",
    "peut-être",
    "on peut le lier",
    "controversé",
    "selon certains",
    "hypothèse",
)
_NOTE_REFERENCE = re.compile(r"\s*\[(?:\d+|réf\. nécessaire|source souhaitée)\]")
_PLACEHOLDER = re.compile(r"^Étymologie manquante ou incomplète", re.IGNORECASE)
_DATE_A_PRECISER = re.compile(r"\((?:Date|Siècle|Année|Période)s?\s+à préciser\)\s*", re.IGNORECASE)
_CITATION = re.compile(r"^«.*»\s*—\s*\(")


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
            self.handle_data("\n" if tag in _PARAGRAPHES else " ")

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
            self.handle_data("\n" if tag in _PARAGRAPHES else " ")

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
    resultat = []
    for s in parseur.sections:
        brut = "".join(s["texte"])
        paragraphes = [p for p in (_propre(x) for x in brut.split("\n")) if p]
        resultat.append({**s, "paragraphes": paragraphes, "texte": " ".join(paragraphes)})
    return resultat


def _groupes_etymologie(paragraphes: list[str]) -> tuple[list[tuple[str | None, str]], list[str]]:
    """Regroupe les paragraphes par entrée (étiquette « (Nom propre 1 et Prénom) » etc.).

    Retourne ([(étiquette, texte)], remarques sur ce qui a été écarté).
    """
    groupes: list[tuple[str | None, list[str]]] = []
    remarques: list[str] = []
    for para in paragraphes:
        if _PLACEHOLDER.match(para):
            continue
        if _CITATION.match(para):
            remarques.append("citation écartée")
            continue
        m = _ETIQUETTE.match(para)
        if m and _DATE.search(m.group(1)):
            m = None  # une date, pas une étiquette
        if m:
            groupes.append((m.group(1).strip(), [para[m.end() :]]))
        elif groupes:
            groupes[-1][1].append(para)
        else:
            groupes.append((None, [para]))
    sortie = []
    for etiquette, morceaux in groupes:
        texte = _DATE_A_PRECISER.sub("", " ".join(morceaux)).strip()
        if texte:
            sortie.append((etiquette, texte))
    return sortie, remarques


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
        if not s["titre"].lower().startswith("étymologie"):
            continue
        groupes, remarques = _groupes_etymologie(s["paragraphes"])
        for etiquette, texte in groupes:
            if etiquette is not None and "prénom" not in etiquette.lower():
                continue  # entrée d'un autre type de mot (nom commun, nom de famille…)
            notes = ["texte rendu (HTML)"]
            trouves = [m for m in _MARQUEURS_INCERTITUDE if m in texte.lower()]
            incertain = [m for m in trouves if not any(m != o and m in o for o in trouves)]
            if incertain:
                notes.append("incertitude : " + ", ".join(incertain))
            texte = _NOTE_REFERENCE.sub("", texte)
            if etiquette:
                notes.append(f"entrée : {etiquette}")
            notes.extend(remarques)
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
                    notes=" ; ".join(notes),
                    fiable=True,
                )
            )
    return extraits
