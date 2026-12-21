"""Tests sur du wikitext SYNTHÉTIQUE (gabarit de mémoire).

À compléter par une validation sur de vrais échantillons (voir le docstring du module).
"""

import bz2
from xml.sax.saxutils import escape

from onomalab.ingest.wiktionnaire import (
    extraire_extraits,
    iterer_dump,
    iterer_echantillons,
    main,
    nettoyer_wikitext,
)

ALEXANDRE = """== {{langue|fr}} ==
=== {{S|étymologie}} ===
: Du [[latin]] ''[[Alexander]]'', lui-même du {{étyl|grc|fr|mot=Ἀλέξανδρος|tr=Aléxandros|sens=qui repousse les hommes}}.<ref>Une référence</ref> {{siècle|XII}}
=== {{S|prénom|fr}} ===
'''Alexandre''' {{pron|a.lɛk.sɑ̃dʁ|fr}} {{m}}
# Prénom masculin.
== {{langue|en}} ==
=== {{S|étymologie}} ===
: Texte d'une autre langue, ignoré.
"""

EAU = """== {{langue|fr}} ==
=== {{S|étymologie}} ===
: Du latin ''aqua''.
=== {{S|nom|fr}} ===
'''eau''' {{f}}
"""


def test_nettoyage_basique():
    texte, ignores = nettoyer_wikitext("Du [[latin|lat.]] ''[[Alexander]]''<!-- c -->.")
    assert texte == "Du lat. Alexander."
    assert ignores == []


def test_modele_etyl_et_notes():
    texte, ignores = nettoyer_wikitext("{{étyl|la|fr|mot=aqua|sens=eau}} {{siècle|XII}}")
    assert texte == "latin aqua (« eau »)"
    assert ignores == ["siècle"]


def test_extrait_prenom():
    extraits = extraire_extraits("Alexandre", ALEXANDRE, annee=2026)
    assert len(extraits) == 1
    e = extraits[0]
    assert e.extrait_id == "wiktionnaire-fr:Alexandre#1"
    assert e.texte == (
        "Du latin Alexander, lui-même du grec ancien Ἀλέξανδρος (« qui repousse les hommes »)."
    )
    assert e.notes == "modèles non rendus : siècle"
    assert not e.fiable  # « siècle » peut porter du contenu : fail-closed
    assert "autre langue" not in e.texte


def test_non_prenom_ignore():
    assert extraire_extraits("eau", EAU, annee=2026) == []


def test_dump_xml_bz2(tmp_path):
    xml = (
        '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/">'
        f"<page><title>Alexandre</title><ns>0</ns><revision><text>{escape(ALEXANDRE)}</text></revision></page>"
        "<page><title>Modèle:x</title><ns>10</ns><revision><text>{{x}}</text></revision></page>"
        f"<page><title>eau</title><ns>0</ns><revision><text>{escape(EAU)}</text></revision></page>"
        "</mediawiki>"
    )
    f = tmp_path / "dump.xml.bz2"
    with bz2.open(f, "wb") as out:
        out.write(xml.encode("utf-8"))
    pages = list(iterer_dump(f))
    assert [t for t, _ in pages] == ["Alexandre", "eau"]  # l'espace Modèle: est écarté
    assert len(extraire_extraits(*pages[0], annee=2026)) == 1


def test_dossier_echantillons_et_apercu(tmp_path, capsys):
    (tmp_path / "Alexandre.wikitext").write_text(ALEXANDRE, encoding="utf-8")
    (tmp_path / "eau.wikitext").write_text(EAU, encoding="utf-8")
    assert [t for t, _ in iterer_echantillons(tmp_path)] == ["Alexandre", "eau"]
    main(["--source", str(tmp_path), "--apercu"])
    sortie = capsys.readouterr().out
    assert "Pages lues : 2 | extraits : 1" in sortie
    assert "Du latin Alexander" in sortie


def test_modeles_sans_contenu_restent_fiables():
    wikitext = (
        "== {{langue|fr}} ==\n=== {{S|étymologie}} ===\n: Du latin ''Marcus''. {{ébauche-étym|fr}}\n"
        "=== {{S|prénom|fr}} ===\n# Prénom.\n"
    )
    [e] = extraire_extraits("Marc", wikitext, annee=2026)
    assert e.fiable
    assert e.notes == "modèles non rendus : ébauche-étym"
