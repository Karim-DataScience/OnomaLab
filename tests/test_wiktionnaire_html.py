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


# Structure inspirée de vraies pages (texte neutre) : plusieurs entrées dans une même section.
MULTI = """
<div class="mw-heading mw-heading2"><h2 id="fr">Français</h2></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie"><span id=".C3.89tymologie"></span><span class="wikt-icon">Étymologie</span></h3></div>
<dl>
<dd><i>(<a href="#Nom_propre_1">Nom propre 1</a> et <a href="#Prénom">Prénom</a>)</i> <span class="siècle"><i>(<abbr title="10"><small>X</small></abbr><sup>e</sup> siècle)</i></span> Du latin <i>Maria</i>, du grec ancien <i>María</i>.</dd>
<dd><i>(<a href="#Nom_propre_2">Nom propre 2</a>)</i> De l’occitan <i>Maria</i>.</dd>
<dd><i>(<a href="#Nom_de_famille">Nom de famille</a>)</i> Un matronyme.</dd>
</dl>
<div class="mw-heading mw-heading3"><h3 id="Prénom">Prénom</h3></div>
<p>Marie</p>
"""

CONTINUATION = """
<div class="mw-heading mw-heading2"><h2 id="fr">Français</h2></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie">Étymologie</h3></div>
<dl>
<dd><i>(<a href="#fr-prénom">Prénom</a>)</i> Du latin <i>Chlodovechus</i>.</dd>
<dd>Suite de la même étymologie.</dd>
<dd>« Une phrase publiée ailleurs. » — (Auteur, <i>Titre</i>, 2004, page 11)</dd>
<dd><i>(<a href="#fr-nom">Nom commun</a>)</i> Étymologie manquante ou incomplète. Si vous la connaissez, vous pouvez l’ajouter.</dd>
</dl>
<div class="mw-heading mw-heading3"><h3 id="fr-prénom">Prénom</h3></div>
<p>Clovis</p>
"""

PLACEHOLDER_DATE = """
<div class="mw-heading mw-heading2"><h2 id="fr">Français</h2></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie">Étymologie</h3></div>
<dl><dd><i>(Date à préciser)</i> Du latin <i>Alexander</i>.</dd></dl>
<div class="mw-heading mw-heading3"><h3 id="Prénom">Prénom</h3></div>
"""


def test_une_seule_entree_prenom_gardee():
    extraits = extraire_depuis_html("Marie", MULTI, annee=2026)
    assert len(extraits) == 1
    e = extraits[0]
    assert e.texte == "(Xe siècle) Du latin Maria, du grec ancien María."
    assert "occitan" not in e.texte and "matronyme" not in e.texte
    assert "entrée : Nom propre 1 et Prénom" in e.notes


def test_continuation_citation_et_placeholder():
    [e] = extraire_depuis_html("Clovis", CONTINUATION, annee=2026)
    assert e.texte == "Du latin Chlodovechus. Suite de la même étymologie."
    assert "Une phrase publiée" not in e.texte
    assert "manquante" not in e.texte
    assert "citation écartée" in e.notes


def test_date_a_preciser_supprimee():
    [e] = extraire_depuis_html("Alexandre", PLACEHOLDER_DATE, annee=2026)
    assert e.texte == "Du latin Alexander."


TOPONYME = """
<div class="mw-heading mw-heading2"><h2 id="fr">Français</h2></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie">Étymologie</h3></div>
<dl>
<dd>Du latin <i>dominicus</i>.</dd>
<dd><i>(<a href="#Île">Île</a>)</i> Du latin <i>dominica</i>, jour où l’île fut découverte.</dd>
</dl>
<div class="mw-heading mw-heading3"><h3 id="Prénom">Prénom</h3></div>
"""

INCERTAIN = """
<div class="mw-heading mw-heading2"><h2 id="fr">Français</h2></div>
<div class="mw-heading mw-heading3"><h3 id="Étymologie">Étymologie</h3></div>
<dl><dd><i>(Siècle à préciser)</i> Du latin <i>Claudius</i>, probablement de <i>claudus</i> pour en
avoir comporté <sup>[1]</sup> (information à préciser ou à vérifier).</dd></dl>
<div class="mw-heading mw-heading3"><h3 id="Prénom">Prénom</h3></div>
"""


def test_etiquette_hors_types_de_mots_ecartee():
    [e] = extraire_depuis_html("Dominique", TOPONYME, annee=2026)
    assert e.texte == "Du latin dominicus."
    assert "île" not in e.texte.lower()


def test_dates_ne_sont_pas_des_etiquettes():
    html = TOPONYME.replace('(<a href="#Île">Île</a>)', "(Xe siècle)")
    [e] = extraire_depuis_html("Dominique", html, annee=2026)
    assert "dominica" in e.texte  # la date n'ouvre pas une nouvelle entrée


def test_marqueurs_d_incertitude_et_notes_de_reference():
    [e] = extraire_depuis_html("Claude", INCERTAIN, annee=2026)
    assert e.texte == (
        "Du latin Claudius, probablement de claudus pour en avoir comporté "
        "(information à préciser ou à vérifier)."
    )
    assert "[1]" not in e.texte and "(information à préciser ou à vérifier)." in e.texte
    assert "incertitude : à préciser ou à vérifier, probablement" in e.notes


def test_resume_qualite_dans_l_apercu(tmp_path, capsys):
    (tmp_path / "Alexandre.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "Claude.html").write_text(INCERTAIN, encoding="utf-8")
    main(["--source", str(tmp_path), "--format", "html", "--apercu"])
    sortie = capsys.readouterr().out
    assert "Avec glose « … » : 1 | courts (< 80 car.) : 0 | incertains : 1" in sortie


def test_resume_et_rapport_fichier(tmp_path):
    (tmp_path / "Alexandre.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "eau.html").write_text(NON_PRENOM, encoding="utf-8")
    rapport = tmp_path / "rapport" / "r.txt"
    main(["--source", str(tmp_path), "--format", "html", "--resume", "--rapport", str(rapport)])
    texte = rapport.read_text(encoding="utf-8")
    assert "Pages sans extrait prénom (1) : eau" in texte
    assert "Extraits sans glose (0)" in texte  # Alexandre a une glose
    assert "Du latin Alexander" not in texte  # --resume : pas le détail des extraits
    assert "«" in texte  # écrit en UTF-8, pas d'erreur d'encodage
