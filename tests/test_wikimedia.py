from onomalab.ingest.wikimedia import etymologie, extraits_du_dossier
from onomalab.qa.checks import GLOSE

WIKTIONARY = """== English ==
=== Etymology ===
From Hebrew (“earth”).
=== Proper noun ===
A male given name.
== German ==
=== Etymology ===
Ignoré.
=== Proper noun ===
A male given name.
"""


def test_wiktionary_garde_les_prenoms_anglais_et_francais(tmp_path):
    (tmp_path / "Adam.txt").write_text(WIKTIONARY, encoding="utf-8")
    [e] = extraits_du_dossier("wiktionary-en", tmp_path, 2026)
    assert e.texte == "English: From Hebrew (“earth”)." and GLOSE.search(e.texte)


def test_wikipedia_ignore_les_pages_qui_ne_parlent_pas_d_un_prenom():
    assert etymologie("wikipedia-fr", "Jade est une pierre.") == ""
    page = "Adam est un prénom.\n== Étymologie ==\nDe l'hébreu."
    assert etymologie("wikipedia-fr", page) == "Adam est un prénom. De l'hébreu."
