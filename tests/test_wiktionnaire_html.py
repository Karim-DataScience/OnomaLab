"""Tests sur du HTML SYNTHÉTIQUE (gabarit MediaWiki de mémoire) : à valider sur de vraies pages."""

from onomalab.ingest.wiktionnaire import main
from onomalab.ingest.wiktionnaire_html import extraire_depuis_html, sections_html

PAGE = """
<div class="mw-parser-output">
<div class="mw-heading mw-heading2"><h2 id="fr">Français</h2><span class="mw-editsection">[<a>modifier le wikicode</a>]</span></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie">Étymologie</h3><span class="mw-editsection">[<a>modifier</a>]</span></div>
<dl><dd>Du <a href="/wiki/latin">latin</a> <i>Alexander</i>, lui-même du grec ancien <i lang="grc">Ἀλέξανδρος</i> (« qui repousse les hommes »).<sup class="reference"><a>[1]</a></sup></dd></dl>
<div class="mw-heading mw-heading3"><h3 id="Prénom">Prénom</h3></div>
<p><b>Alexandre</b> <span class="API">a.lɛk.sɑ̃dʁ</span></p>
<div class="mw-heading mw-heading2"><h2 id="en">Anglais</h2></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie_2">Étymologie</h3></div>
<dl><dd>Texte d'une autre langue.</dd></dl>
</div>
"""

NON_PRENOM = """
<div class="mw-heading mw-heading2"><h2 id="fr">Français</h2></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie">Étymologie</h3></div>
<dl><dd>Du latin aqua.</dd></dl>
<div class="mw-heading mw-heading3"><h3 id="Nom_commun">Nom commun</h3></div>
"""


def test_sections():
    titres = [s["titre"] for s in sections_html(PAGE)]
    assert titres == ["Français", "Étymologie", "Prénom", "Anglais", "Étymologie"]


def test_extrait_html():
    [e] = extraire_depuis_html("Alexandre", PAGE, annee=2026)
    assert e.texte == (
        "Du latin Alexander, lui-même du grec ancien Ἀλέξανδρος (« qui repousse les hommes »)."
    )
    assert e.fiable
    assert "autre langue" not in e.texte
    assert "modifier" not in e.texte and "[1]" not in e.texte


def test_non_prenom_html():
    assert extraire_depuis_html("eau", NON_PRENOM, annee=2026) == []


def test_cli_html(tmp_path, capsys):
    (tmp_path / "Alexandre.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "eau.html").write_text(NON_PRENOM, encoding="utf-8")
    main(["--source", str(tmp_path), "--format", "html", "--apercu"])
    sortie = capsys.readouterr().out
    assert "Pages lues : 2 | extraits : 1 | non fiables : 0" in sortie
    assert "Du latin Alexander" in sortie
