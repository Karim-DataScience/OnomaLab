import pytest
from pydantic import ValidationError

from onomalab.schema import Affirmation, FichePrenom, Popularite


def test_affirmation_sans_source_refusee():
    with pytest.raises(ValidationError):
        Affirmation(texte="x", sources=[], confiance="atteste")


def test_confiance_invalide_refusee(source):
    with pytest.raises(ValidationError):
        Affirmation(texte="x", sources=[source], confiance="certain")


def test_fiche_francaise_valide(fiche_francais):
    assert fiche_francais.packs == ["francais"]
    assert len(fiche_francais.affirmations()) == 2


def test_hook_trop_long_refuse(affirmation):
    with pytest.raises(ValidationError):
        FichePrenom(
            prenom="X",
            genre="M",
            packs=["francais"],
            origine=affirmation,
            signification=affirmation,
            accroche_hook=" ".join(["mot"] * 12),
        )


def test_hook_limite_accepte(affirmation):
    f = FichePrenom(
        prenom="X",
        genre="M",
        packs=["francais"],
        origine=affirmation,
        signification=affirmation,
        accroche_hook=" ".join(["mot"] * 11),
    )
    assert f.accroche_hook


def test_pack_inconnu_refuse(affirmation):
    with pytest.raises(ValidationError):
        FichePrenom(
            prenom="X",
            genre="M",
            packs=["klingon"],
            origine=affirmation,
            signification=affirmation,
            accroche_hook="ok",
        )


def test_graphie_obligatoire_pour_amazigh(affirmation):
    with pytest.raises(ValidationError):
        FichePrenom(
            prenom="Yanis",
            genre="M",
            packs=["francais", "amazigh"],
            origine=affirmation,
            signification=affirmation,
            accroche_hook="ok",
        )


def test_multi_packs_avec_graphie(affirmation, graphie):
    f = FichePrenom(
        prenom="Yanis",
        genre="M",
        packs=["francais", "amazigh"],
        graphie=graphie,
        origine=affirmation,
        signification=affirmation,
        accroche_hook="ok",
        popularite=Popularite(pic_annee=2018, total_naissances=45200),
    )
    assert f.popularite.pic_annee == 2018
