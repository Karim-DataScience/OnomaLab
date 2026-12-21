from pathlib import Path

import pytest

from onomalab.ingest import connecter
from onomalab.ingest.wikidata import (
    charger_prenoms_wikidata,
    charger_relations_wikidata,
    equivalents,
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
