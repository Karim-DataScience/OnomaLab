import pytest

from onomalab.ingest import connecter
from onomalab.ingest.wiktionnaire import extraire_extraits
from onomalab.qa import verifier_fiche
from onomalab.rag import (
    Extrait,
    SourceNonVerifiee,
    chercher,
    indexer_extraits,
    textes_par_id,
)
from onomalab.schema import Affirmation, FichePrenom, PackConfig


def _pack(statut="verifie", sources_id="wiktionnaire-fr"):
    return PackConfig.model_validate(
        {
            "id": "francais",
            "compte": "MonPrénomFrançais",
            "langue": "Français",
            "sources": [
                {
                    "id": sources_id,
                    "nom": "Wiktionnaire",
                    "type": "dictionnaire_en_ligne",
                    "statut": statut,
                    "licence": "CC BY-SA",
                }
            ],
        }
    )


def _extrait(titre="Alexandre", texte="Du latin Alexander.", **kw):
    base = dict(
        extrait_id=f"wiktionnaire-fr:{titre}#1",
        source_id="wiktionnaire-fr",
        pack="francais",
        prenom=titre,
        texte=texte,
        livre="Wiktionnaire",
        auteur="Contributeurs du Wiktionnaire",
        annee=2026,
        page=titre,
        licence="CC BY-SA",
    )
    base.update(kw)
    return Extrait(**base)


def test_source_non_verifiee_refusee():
    con = connecter()
    with pytest.raises(SourceNonVerifiee, match="a_verifier"):
        indexer_extraits(con, [_extrait()], _pack(statut="a_verifier"))


def test_source_inconnue_refusee():
    con = connecter()
    with pytest.raises(SourceNonVerifiee, match="absente"):
        indexer_extraits(con, [_extrait()], _pack(sources_id="autre"))


def test_pack_incoherent_refuse():
    con = connecter()
    with pytest.raises(ValueError):
        indexer_extraits(con, [_extrait(pack="turc")], _pack())


def test_indexation_et_recherche_avec_variantes():
    con = connecter()
    n = indexer_extraits(
        con, [_extrait("Yanis", "Texte A."), _extrait("Yannis", "Texte B.")], _pack()
    )
    assert n == 2
    assert [e.prenom for e in chercher(con, "yanis")] == ["Yanis"]
    assert {e.prenom for e in chercher(con, "Yanis", variantes=["Yannis"])} == {"Yanis", "Yannis"}
    assert chercher(con, "Yanis", pack="turc") == []
    assert chercher(con, "Inconnu") == []


def test_reindexation_idempotente():
    con = connecter()
    indexer_extraits(con, [_extrait("Yanis")], _pack())
    indexer_extraits(con, [_extrait("Yanis", "Nouveau texte.")], _pack())
    res = chercher(con, "Yanis")
    assert len(res) == 1
    assert res[0].texte == "Nouveau texte."


def test_chaine_complete_extrait_vers_controle_qualite():
    wikitext = (
        "== {{langue|fr}} ==\n=== {{S|étymologie}} ===\n"
        ": Du latin ''Alexander'' (« défenseur »).\n=== {{S|prénom|fr}} ===\n# Prénom.\n"
    )
    con = connecter()
    indexer_extraits(con, extraire_extraits("Alexandre", wikitext, annee=2026), _pack())
    extraits = chercher(con, "Alexandre")
    aff = Affirmation(
        texte="Un prénom venu du latin.", sources=[extraits[0].vers_source()], confiance="atteste"
    )
    fiche = FichePrenom(
        prenom="Alexandre",
        genre="M",
        packs=["francais"],
        origine=aff,
        signification=aff,
        accroche_hook="Un prénom de conquérant",
    )
    assert verifier_fiche(fiche, textes_par_id(extraits)) == []
    assert verifier_fiche(fiche, {})  # sans extraits récupérés : problème signalé


def test_extraits_non_fiables_jamais_indexes():
    con = connecter()
    n = indexer_extraits(
        con,
        [_extrait("Yanis"), _extrait("Leo", fiable=False, notes="modèles non rendus : date")],
        _pack(),
    )
    assert n == 1
    assert chercher(con, "Leo") == []
    assert chercher(con, "Yanis")[0].fiable


def test_titre_exact_passe_en_premier():
    con = connecter()
    indexer_extraits(
        con,
        [
            _extrait("Clement", "Nom anglais."),
            _extrait("Clément", "Du latin Clemens."),
        ],
        _pack(),
    )
    assert [e.prenom for e in chercher(con, "Clément")] == ["Clément", "Clement"]
    assert [e.prenom for e in chercher(con, "Clement")] == ["Clement", "Clément"]
