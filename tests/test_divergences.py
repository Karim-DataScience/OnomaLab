from onomalab.qa.divergences import divergent, par_source


def test_latin_vehicule_n_est_pas_une_divergence():
    s = par_source([("a:x#1", "Du latin, pris à l'hébreu."), ("b:x#1", "From Hebrew.")])
    assert not divergent(s)


def test_deux_langues_differentes_divergent():
    s = par_source([("a:x#1", "Origine arabe."), ("b:x#1", "D'origine germanique.")])
    assert divergent(s)
