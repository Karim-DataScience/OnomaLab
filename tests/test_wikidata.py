from pathlib import Path

import pytest

from onomalab.ingest import connecter
from onomalab.ingest.wikidata import (
    charger_libelles_wikidata,
    charger_prenoms_wikidata,
    charger_relations_wikidata,
    chercher_prenoms,
    equivalents,
    graphies,
)

FIXTURES = Path(__file__).parent / "fixtures" / "wikidata"


@pytest.fixture
def con():
    c = connecter()
    charger_prenoms_wikidata(c, FIXTURES / "prenoms_exemple.json")
    charger_relations_wikidata(c, FIXTURES / "relations_exemple.json")
    return c


def test_prenoms_genre_langues_ecritures(con):
    ligne = con.execute(
        "SELECT genre, langues, ecritures FROM wd_prenoms WHERE qid = 'Q4925914'"
    ).fetchone()
    assert ligne[0] == "M"
    assert {"français", "espagnol", "anglais"} <= set(ligne[1])
    assert ligne[2] == ["écriture latine"]


def test_prenom_homonyme_deux_items(con):
    marie = con.execute(
        "SELECT qid, genre FROM wd_prenoms WHERE label_norm = 'marie' ORDER BY qid"
    ).fetchall()
    assert {g for _, g in marie} == {"F", "Mixte"}
    assert len(marie) == 2


def test_equivalents_utiles_et_filtres(con):
    eq = equivalents(con, "Alexandre")
    assert {"Alejandro", "Alessandro", "Alexander"} <= set(eq)
    assert "Alexandre" not in eq  # lien vers soi-même écarté
    assert not any(e.startswith("Q2") for e in eq)  # formes sans libellé écartées


def test_dedoublonnage_symetrique(con):
    assert equivalents(con, "Marie").count("Mare") == 1


def test_autre_genre_separe_des_equivalents(con):
    assert {"Gabriela", "Gabriele"} <= set(equivalents(con, "Gabriel", "autre_genre"))
    assert "Gabriela" not in equivalents(con, "Gabriel")


def test_stats_relations():
    c = connecter()
    stats = charger_relations_wikidata(c, FIXTURES / "relations_exemple.json")
    assert stats["lignes"] > stats["relations"] > 0
    assert stats["sans_libelle"] > 0 and stats["meme_nom"] > 0


def test_mauvais_format(tmp_path):
    f = tmp_path / "x.json"
    f.write_text('{"results": {}}', encoding="utf-8")
    with pytest.raises(ValueError, match="liste attendue"):
        charger_relations_wikidata(connecter(), f)


def test_yanis_retrouve_par_forme_normalisee():
    c = connecter()
    charger_prenoms_wikidata(
        c, [FIXTURES / "prenoms_exemple.json", FIXTURES / "prenoms_exemple_2.json"]
    )
    [yanis] = chercher_prenoms(c, "Yanis")
    assert yanis["qid"] == "Q98842676"
    assert yanis["genre"] == "M" and yanis["langues"] == ["grec moderne"]
    assert yanis["ecritures"] == ["alphabet grec"]
    assert len(chercher_prenoms(c, "Adam")) == 2  # un élément grec, un latin
    assert chercher_prenoms(c, "Ronan")[0]["langues"] == ["irlandais"]


def test_fusion_de_plusieurs_exports():
    c = connecter()
    stats = charger_prenoms_wikidata(
        c, [FIXTURES / "prenoms_exemple.json", FIXTURES / "prenoms_exemple_2.json"]
    )
    assert stats["prenoms"] > 5  # 5 + ceux du second export, rien n'est écrasé
    assert chercher_prenoms(c, "Gabriel")


def test_graphies_sans_les_copies():
    c = connecter()
    stats = charger_libelles_wikidata(c, FIXTURES / "libelles_exemple.json")
    assert stats["libelles"] == 14
    assert graphies(c, "Alexandre") == [("ar", "ألكساندر"), ("he", "אלכסנדר")]
    assert graphies(c, "Léa") == [("he", "לאה")]  # kab et tr sont des copies : écartés
    assert graphies(c, "Marie", ("fa",)) == [("fa", "ماری")]
    assert graphies(c, "Alexandre", ("kab", "tr")) == []
