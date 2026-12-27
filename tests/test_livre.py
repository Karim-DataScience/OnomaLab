from onomalab.generate.pipeline import _nettoyer
from onomalab.ingest.btn import lire
from onomalab.ingest.livre import decouper, fusionner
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


def test_un_extrait_par_prenom_et_vedette_avec_genre():
    articles = decouper(["Adam ♂ Hebrew.\nAdam m. again."], {"adam": "Adam"})
    assert len(articles) == 2
    assert fusionner(articles) == [("Adam", 1, "Adam ♂ Hebrew. Adam m. again.")]


def test_profil_hanks_garde_les_renvois_en_capitales():
    page = "Adam (m.) Hebrew, see\nADAMINA.\nAdamina (f.) Scottish."
    assert decouper([page], {"adam": "Adam"}, profil="hanks") == [
        ("Adam", 1, "Adam (m.) Hebrew, see ADAMINA.")
    ]


def test_profil_tanet_ne_garde_que_l_etymologie():
    page = (
        "ADRIEN\n8\nî Adrien\nAdria, Adriana\n• ÉTYMOLOGIE Du latin Adria¬\n"
        "nus. • HISTOIRE Saint Adrien."
    )
    assert decouper([page], {"adrien": "Adrien"}, profil="tanet") == [
        ("Adrien", 1, "Étymologie : Du latin Adrianus.")
    ]


def test_nettoyage_des_asterisques_et_crochets_vides():
    assert _nettoyer("Du francique *hugi [,] « esprit »") == "Du francique hugi « esprit »"
