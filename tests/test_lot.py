import json

import pytest

from onomalab.generate.lot import executer_lot
from tests.test_generation import FauxLLM, _base, reponse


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
