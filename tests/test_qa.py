from onomalab.qa import longest_common_run, verifier_fiche
from onomalab.schema import Affirmation, FichePrenom, Source


def test_longest_common_run():
    a = "le prénom vient du grec ancien et signifie défenseur"
    b = "ce prénom vient du grec ancien selon le dictionnaire"
    assert longest_common_run(a, b) == 5  # "prénom vient du grec ancien"


def test_run_vide():
    assert longest_common_run("", "abc") == 0


def test_fiche_ok(fiche_francais):
    extraits = {"ex-001": "Texte source totalement différent (« lumière »)."}
    assert verifier_fiche(fiche_francais, extraits) == []


def test_signification_sans_glose(fiche_francais):
    problemes = verifier_fiche(fiche_francais, {"ex-001": "Texte source sans aucun sens donné."})
    assert any("aucun extrait cité ne donne un sens" in p for p in problemes)


def test_signification_absente_est_acceptee(source, affirmation):
    fiche = FichePrenom(
        prenom="X", genre="M", packs=["francais"], origine=affirmation,
        signification=None, accroche_hook="ok",
    )  # fmt: skip
    assert verifier_fiche(fiche, {"ex-001": "Texte source sans glose."}) == []


def test_extrait_inconnu(fiche_francais):
    problemes = verifier_fiche(fiche_francais, {})
    assert any("extrait inconnu" in p for p in problemes)


def test_copie_detectee(source):
    texte = "un deux trois quatre cinq six sept huit neuf dix onze douze"
    aff = Affirmation(texte=texte, sources=[source], confiance="atteste")
    fiche = FichePrenom(
        prenom="X",
        genre="F",
        packs=["francais"],
        origine=aff,
        signification=aff,
        accroche_hook="ok",
    )
    problemes = verifier_fiche(fiche, {"ex-001": texte})
    assert any("copie de 12 mots" in p for p in problemes)


def test_dix_mots_tolere(source):
    texte = "un deux trois quatre cinq six sept huit neuf dix"
    aff = Affirmation(texte=texte, sources=[source], confiance="atteste")
    fiche = FichePrenom(
        prenom="X",
        genre="F",
        packs=["francais"],
        origine=aff,
        signification=None,
        accroche_hook="ok",
    )
    assert verifier_fiche(fiche, {"ex-001": texte}) == []


def test_debattu_sans_alerte(source):
    aff = Affirmation(texte="Sens discuté.", sources=[source], confiance="debattu")
    fiche = FichePrenom(
        prenom="X",
        genre="M",
        packs=["francais"],
        origine=aff,
        signification=aff,
        accroche_hook="ok",
    )
    assert any("debattu" in p for p in verifier_fiche(fiche, {"ex-001": "autre"}))
    fiche.alertes.append("Sources contradictoires")
    assert not any("debattu" in p for p in verifier_fiche(fiche, {"ex-001": "autre"}))


def test_source_model_importable():
    assert Source.model_fields["extrait_id"].is_required()
