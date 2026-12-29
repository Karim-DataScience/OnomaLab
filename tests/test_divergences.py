from onomalab.ingest.texte import phrases_par_nom
from onomalab.ingest.wikimedia import etymologie
from onomalab.qa.divergences import divergent, par_source


def test_latin_vehicule_n_est_pas_une_divergence():
    s = par_source([("a:x#1", "Du latin, pris à l'hébreu."), ("b:x#1", "From Hebrew.")])
    assert not divergent(s)


def test_deux_langues_differentes_divergent():
    s = par_source([("a:x#1", "Origine arabe."), ("b:x#1", "D'origine germanique.")])
    assert divergent(s)


def test_texte_brut_exige_le_nom_et_un_indice():
    texte = (
        "Adam is a Hebrew word meaning red earth, as is told.\n\n"
        "Adam went home that day, quietly and alone."
    )
    assert phrases_par_nom(texte, ["Adam", "Eve"]) == {
        "Adam": "Adam is a Hebrew word meaning red earth, as is told."
    }


def test_texte_brut_ignore_tableaux_et_mentions_lointaines():
    texte = (
        "│Luke │Luc │ Latin Lucas is the form derived in Italian and in Spanish │\n\n"
        "A very long story about many other persons and places ends with Lucas, a Greek."
    )
    assert phrases_par_nom(texte, ["Lucas"]) == {}


def test_wikipedia_anglaise_sans_origine_ne_compte_pas():
    assert etymologie("wikipedia-en", "Hugo is a given name.") == ""
