from onomalab.ingest.texte import phrases_par_nom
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
