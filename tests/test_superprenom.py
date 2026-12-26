from onomalab.ingest.superprenom import extraire
from onomalab.qa.checks import porte_un_sens


def test_superprenom_et_dictionnaire(tmp_path):
    f = tmp_path / "o.csv"
    f.write_text("\ufeffprenom,origine,signification\nClara,Latin,Claire\n", encoding="utf-8")
    [e] = extraire(f, ["Clara", "Zoé"], 2026)
    assert e.texte == "Origine : Latin. Signification : « Claire »."
    assert porte_un_sens("ferriere-1898:Adam#1", "Adam, hébreu, l'homme.")
    assert not porte_un_sens("wiktionnaire-fr:Adam#1", "Adam, hébreu, l'homme.")
