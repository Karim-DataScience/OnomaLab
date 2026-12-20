import pytest

from onomalab.schema import Affirmation, FichePrenom, Graphie, Source


@pytest.fixture
def source():
    return Source(livre="Livre test", auteur="Auteur", annee=1868, page="12", extrait_id="ex-001")


@pytest.fixture
def affirmation(source):
    return Affirmation(texte="Un prénom venu du grec.", sources=[source], confiance="atteste")


@pytest.fixture
def fiche_francais(affirmation):
    return FichePrenom(
        prenom="Alexandre",
        genre="M",
        packs=["francais"],
        origine=affirmation,
        signification=affirmation,
        accroche_hook="Ce prénom veut dire défenseur des hommes",
    )


@pytest.fixture
def graphie():
    return Graphie(ecriture_originale="ⵢⴰⵏⵉⵙ", systeme="Tifinagh", phonetique="ya-nis")
