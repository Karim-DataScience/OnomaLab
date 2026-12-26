from onomalab.ingest.btn import lire
from onomalab.ingest.livre import decouper
from onomalab.ingest.wikimedia import etymologie


def test_decoupage_par_vedette_avec_page():
    pages = ["ADAM, de l'hébreu : terre ro-\nuge.\nZOÉ, vie.", "Louis, du franc."]
    articles = decouper(pages, {"adam": "Adam", "louis": "Louis"})
    assert articles == [
        ("Adam", 1, "ADAM, de l'hébreu : terre rouge."),
        ("Louis", 2, "Louis, du franc."),
    ]


def test_article_hors_liste_et_pages_hors_bornes():
    pages = ["Adam, hébreu, ancien.", "Agathe, grec, bonne.\nAgnès, grec, chaste."]
    noms = {"adam": "Adam", "agathe": "Agathe"}
    assert decouper(pages, noms, debut=2) == [("Agathe", 2, "Agathe, grec, bonne.")]


def test_page_wikipedia_sans_etymologie_ne_compte_pas():
    assert etymologie("wikipedia-fr", "Hugo est un prénom masculin.") == ""


def test_export_btn(tmp_path):
    f = tmp_path / "btn.txt"
    f.write_text("# licence\nHugo\tm\tHugh,Hugues\n", encoding="utf-8")
    assert lire(f) == [("Hugo", "hugo", "M", ["Hugh", "Hugues"])]
