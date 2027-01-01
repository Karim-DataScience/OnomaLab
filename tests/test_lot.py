import json

import pytest

from onomalab.generate.lot import executer_lot
from onomalab.generate.pipeline import _sans_appoint, produire_fiche
from onomalab.qa.checks import porte_un_sens
from tests.test_generation import ID_ALEX, FauxLLM, _base, _extrait, reponse


def test_lot_ecrit_puis_reprend(tmp_path):
    con = _base(tmp_path)
    llm = FauxLLM(reponse())
    assert executer_lot(con, llm, tmp_path / "lot")["ecrites"] == 1
    fichier = tmp_path / "lot" / "fiches.jsonl"
    fichier.write_text(fichier.read_text(encoding="utf-8") + '{"modele', encoding="utf-8")
    bilan = executer_lot(con, llm, tmp_path / "lot")
    assert bilan == {"deja": 1, "ecrites": 0, "refusees": 0} and len(llm.appels) == 1
    [ligne] = fichier.read_text(encoding="utf-8").splitlines()
    assert json.loads(ligne)["fiche"]["prenom"] == "Alexandre"


def test_lot_refuse_de_melanger_les_modeles(tmp_path):
    con = _base(tmp_path)
    llm = FauxLLM(reponse())
    executer_lot(con, llm, tmp_path / "lot")
    llm.modele = "autre"
    with pytest.raises(ValueError, match="--sortie"):
        executer_lot(con, llm, tmp_path / "lot")


def test_sens_affirme_dans_l_origine_sans_glose_refuse(tmp_path):
    con = _base(tmp_path)
    llm = FauxLLM(*[reponse(texte="Un prénom qui signifie lumière.")] * 3)
    res = produire_fiche(con, "Alexandre", llm)
    assert not res.ok and any("affirme un sens" in x for x in res.problemes)


def test_deux_sens_reunis_sont_refaits_puis_signales(tmp_path):
    con = _base(tmp_path, [_extrait("Alexandre", "Un mot signifiant « homme ».")])
    sig = {"texte": "« Homme », mais aussi « roi ».", "extrait_ids": [ID_ALEX]}
    llm = FauxLLM(*[reponse(signification={**sig, "confiance": "debattu"})] * 3)
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.tentatives == 3
    assert "plusieurs sens réunis dans la signification" in res.fiche.alertes


def test_sens_sans_guillemets_reconnu():
    assert porte_un_sens("wikipedia-fr:X#1", "Ce nom signifie noble.")
    assert porte_un_sens("wiktionary-en:X#1", "A word meaning earth.")
    assert not porte_un_sens("wiktionary-en:X#1", "It is by no means certain.")


def test_appoint_masque_quand_une_source_principale_donne_un_sens():
    class E:
        def __init__(self, i, texte):
            self.extrait_id, self.texte = i, texte

    appoint = E("superprenom:X#1", "Signification : « Éclairé ».")
    avec = E("wikipedia-fr:X#1", "Ce nom signifie noble.")
    sans = E("wikipedia-fr:X#2", "Prénom d'origine latine.")
    assert _sans_appoint([appoint, avec]) == [avec]
    assert _sans_appoint([appoint, sans]) == [appoint, sans]
