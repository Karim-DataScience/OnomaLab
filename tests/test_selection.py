import json

import pytest

from onomalab.ingest import charger_insee, connecter
from onomalab.ingest.selection import (
    classer_par_popularite,
    lire_titres,
    main,
    manquants_wiktionnaire,
    titre_depuis_insee,
)

CSV = """sexe;prenom;periode;valeur
1;JEAN;1950;1000
1;JEAN;1960;500
2;HELENE;1950;200
1;ALEX;2000;300
2;MARIE;1950;900
"""

TITRES = [
    {"titre": "Jean", "genre": "M"},
    {"titre": "Hélène", "genre": "F"},
    {"titre": "Marie", "genre": "F"},
    {"titre": "Rareté", "genre": "F"},
]


@pytest.fixture
def con(tmp_path):
    f = tmp_path / "nat.csv"
    f.write_text(CSV, encoding="utf-8")
    c = connecter()
    charger_insee(c, f)
    return c


def test_classement_et_accents(con):
    classes = classer_par_popularite(con, TITRES)
    assert [(c["titres"], c["naissances"]) for c in classes] == [
        (["Jean"], 1500),
        (["Marie"], 900),
        (["Hélène"], 200),  # HELENE sans accent retrouvé
        (["Rareté"], 0),
    ]


def test_graphies_d_un_meme_prenom_comptees_une_fois(con):
    titres = [*TITRES, {"titre": "Helene", "genre": "F"}, {"titre": "Hélène", "genre": "F"}]
    groupe = next(g for g in classer_par_popularite(con, titres) if "Hélène" in g["titres"])
    assert groupe["titres"] == ["Helene", "Hélène"]
    assert groupe["naissances"] == 200  # pas 400


def test_depuis_une_annee(con):
    classes = classer_par_popularite(con, TITRES, depuis=1960)
    assert (classes[0]["titres"], classes[0]["naissances"]) == (["Jean"], 500)
    assert classes[1]["naissances"] == 0


def test_minimum_ecarte_les_prenoms_sans_naissance(con):
    classes = classer_par_popularite(con, TITRES, min_naissances=1)
    assert ["Rareté"] not in [c["titres"] for c in classes]


def test_titre_depuis_insee():
    assert titre_depuis_insee("JEAN-PIERRE") == "Jean-Pierre"


def test_manquants_du_wiktionnaire(con):
    assert manquants_wiktionnaire(con, TITRES) == [{"prenom": "ALEX", "naissances": 300}]


def test_lire_titres_fusionne_les_genres(tmp_path):
    f = tmp_path / "t.json"
    f.write_text(
        json.dumps(
            [
                {"titre": "Camille", "genre": "M"},
                {"titre": "Camille", "genre": "F"},
                {"titre": "Léa", "genre": "F"},
            ]
        ),
        encoding="utf-8",
    )
    assert lire_titres(f) == [
        {"titre": "Camille", "genre": "Mixte", "categorie": None},
        {"titre": "Léa", "genre": "F", "categorie": None},
    ]


def test_lire_titres_format_invalide(tmp_path):
    f = tmp_path / "t.json"
    f.write_text('{"a": 1}', encoding="utf-8")
    with pytest.raises(ValueError):
        lire_titres(f)


def test_cli(tmp_path, capsys):
    csv = tmp_path / "nat.csv"
    csv.write_text(CSV, encoding="utf-8")
    db = tmp_path / "t.duckdb"
    c = connecter(db)
    charger_insee(c, csv)
    c.close()
    titres = tmp_path / "titres.json"
    titres.write_text(json.dumps(TITRES), encoding="utf-8")
    sortie = tmp_path / "selection.txt"
    main(["--titres", str(titres), "--db", str(db), "--top", "2", "--sortie", str(sortie)])
    assert sortie.read_text(encoding="utf-8").splitlines() == ["Jean", "Marie"]
    texte = capsys.readouterr().out
    assert "groupes de prénoms : 3" in texte  # Rareté n'a aucune naissance
    assert "ALEX" in texte


def test_cli_avec_manquants(tmp_path):
    csv = tmp_path / "nat.csv"
    csv.write_text(CSV, encoding="utf-8")
    db = tmp_path / "t.duckdb"
    c = connecter(db)
    charger_insee(c, csv)
    c.close()
    titres = tmp_path / "titres.json"
    titres.write_text(json.dumps(TITRES), encoding="utf-8")
    sortie = tmp_path / "selection.txt"
    main(
        [
            "--titres",
            str(titres),
            "--db",
            str(db),
            "--top",
            "1",
            "--avec-manquants",
            "1",
            "--sortie",
            str(sortie),
        ]
    )
    assert sortie.read_text(encoding="utf-8").splitlines() == ["Jean", "Alex"]


def test_fichier_ecrit_par_powershell_avec_bom(tmp_path):
    f = tmp_path / "t.json"
    f.write_bytes(b"\xef\xbb\xbf" + json.dumps([{"titre": "Léa", "genre": "F"}]).encode("utf-8"))
    assert lire_titres(f)[0]["titre"] == "Léa"
