import pytest

from onomalab.ingest import charger_insee, connecter, popularite

CSV = """sexe;preusuel;annais;nombre
1;YANIS;2017;4000
1;YANIS;2018;4500
1;YANIS;2019;3000
2;YANIS;2018;5
1;YANNIS;2018;1000
1;_PRENOMS_RARES;2018;12345
1;AARON;XXXX;40
2;ISIK;2010;15
2;HELENE;1950;200
"""


@pytest.fixture
def con(tmp_path):
    f = tmp_path / "nat.csv"
    f.write_text(CSV, encoding="utf-8")
    c = connecter()
    charger_insee(c, f)
    return c


def test_stats_chargement(tmp_path):
    f = tmp_path / "nat.csv"
    f.write_text(CSV, encoding="utf-8")
    stats = charger_insee(connecter(), f)
    assert stats["lignes_csv"] == 9
    assert stats["lignes_retenues"] == 7
    assert stats["lignes_ecartees"] == 2
    assert stats["format"].startswith("ancien")


def test_rares_et_xxxx_ecartes(con):
    assert popularite(con, "Aaron") is None
    assert (
        con.execute("SELECT count(*) FROM naissances WHERE prenom LIKE '_PRENOMS%'").fetchone()[0]
        == 0
    )


def test_pic_et_total_tous_sexes(con):
    p = popularite(con, "Yanis")
    assert (p.pic_annee, p.total_naissances) == (2018, 11505)


def test_filtre_sexe(con):
    p = popularite(con, "yanis", sexe="M")
    assert (p.pic_annee, p.total_naissances) == (2018, 11500)


def test_variantes_additionnees(con):
    p = popularite(con, "Yanis", sexe="M", variantes=["Yannis"])
    assert p.total_naissances == 12500


def test_normalisation_turc_et_accents(con):
    assert popularite(con, "Işık").total_naissances == 15
    assert popularite(con, "Hélène").pic_annee == 1950


def test_inconnu(con):
    assert popularite(con, "Zzzzz") is None


def test_colonnes_manquantes(tmp_path):
    f = tmp_path / "mauvais.csv"
    f.write_text("a;b\n1;2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="format INSEE non reconnu"):
        charger_insee(connecter(), f)


def test_fichier_absent(tmp_path):
    with pytest.raises(FileNotFoundError):
        charger_insee(connecter(), tmp_path / "absent.csv")


def test_egalite_prend_annee_la_plus_ancienne(tmp_path):
    f = tmp_path / "eg.csv"
    f.write_text("sexe;preusuel;annais;nombre\n1;LEO;2001;100\n1;LEO;2005;100\n", encoding="utf-8")
    c = connecter()
    charger_insee(c, f)
    assert popularite(c, "Leo").pic_annee == 2001


CSV_2026 = """sexe;prenom;periode;valeur;rang
1;YANIS;2017;4000;12
1;YANIS;2018;4500;10
2;YANIS;2018;5;3000
1;YANNIS;2018;1000;60
2;ISIK;2010;15;900
2;HÉLÈNE;1950;200;40
1;ODDITE;2018;;100
"""


def test_format_2026(tmp_path):
    f = tmp_path / "prenoms-2025-nat.csv"
    f.write_text(CSV_2026, encoding="utf-8")
    c = connecter()
    stats = charger_insee(c, f)
    assert stats["format"].startswith("2026")
    assert stats["lignes_ecartees"] == 1  # valeur vide
    p = popularite(c, "Yanis", sexe="M", variantes=["Yannis"])
    assert (p.pic_annee, p.total_naissances) == (2018, 9500)
    assert popularite(c, "Helene").pic_annee == 1950
    assert popularite(c, "Işık").total_naissances == 15


def test_format_2026_avec_guillemets(tmp_path):
    f = tmp_path / "q.csv"
    f.write_text(
        '"sexe";"prenom";"periode";"valeur";"rang"\n"1";"LEO";"2001";"100";"1"\n', encoding="utf-8"
    )
    c = connecter()
    charger_insee(c, f)
    assert popularite(c, "Leo").total_naissances == 100
