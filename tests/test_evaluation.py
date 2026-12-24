import json

from onomalab.generate.evaluation import choisir_prenoms, evaluer, main, resume
from onomalab.generate.pipeline import Journal
from tests.test_generation import ID_ALEX, FauxLLM, _base, _extrait, reponse

GLOSE_ADAM = "Du latin Adam, de l'hébreu adama (« terre »)."


def _con(tmp_path):
    return _base(
        tmp_path,
        [
            _extrait("Alexandre", "Du latin Alexander, emprunté au grec ancien."),
            _extrait("Clara", "Du latin Clara (« claire »)."),
        ],
    )


def test_mesures_de_l_evaluation(tmp_path):
    con = _con(tmp_path)
    sig = {"texte": "Un défenseur.", "extrait_ids": [ID_ALEX], "confiance": "atteste"}
    llm = FauxLLM(reponse(signification=sig))  # invente un sens absent des extraits d'Alexandre
    rapport = evaluer(con, llm, ["Alexandre", "Zzz"], journal=Journal(tmp_path / "r.jsonl"))
    assert rapport["prenoms"] == 2 and rapport["fiches_ok"] == 1
    assert rapport["refus"] == {"non attesté : aucun extrait indexé": 1}
    assert rapport["significations_retirees"] == 1 and rapport["significations_inventees"] == 0
    assert rapport["fiches_premier_essai"] == 1
    texte = resume(rapport)
    assert "Fiches produites : 1/2" in texte
    assert "Significations retirées par le code : 1" in texte
    assert "Refusés :" in texte and "Zzz" in texte and "aucun extrait indexé" in texte
    assert "debit_tokens_par_s" in rapport and "débit approx." in texte


def test_signification_manquee(tmp_path):
    con = _con(tmp_path)
    con.execute("INSERT INTO naissances VALUES ('F', 'CLARA', 'clara', 2010, 900)")
    rapport = evaluer(
        con,
        FauxLLM(reponse(ids=("wiktionnaire-fr:Clara#1",))),
        ["Clara"],
    )
    assert rapport["fiches_ok"] == 1
    assert rapport["significations_manquees"] == 1  # glose « claire » présente, signification nulle


def test_choix_automatique_stable(tmp_path):
    con = _con(tmp_path)
    assert sorted(choisir_prenoms(con, 5)) == ["Alexandre", "Clara"]
    assert choisir_prenoms(con, 1) == choisir_prenoms(con, 1)


def test_cli_eval(tmp_path, capsys):
    _con(tmp_path).close()
    from tests.test_generation import _Serveur

    serveur = _Serveur(reponse())
    try:
        main(
            [
                "--prenoms", "Alexandre",
                "--fournisseur", "compatible", "--url", serveur.url + "/v1", "--modele", "m/x",
                "--db", str(tmp_path / "t.duckdb"),
                "--sortie", str(tmp_path / "evals"),
                "--journal", str(tmp_path / "runs.jsonl"),
            ]
        )  # fmt: skip
    finally:
        serveur.fermer()
    assert "Fiches produites : 1/1" in capsys.readouterr().out
    [rapport] = list((tmp_path / "evals").glob("m_x_fiche-v4_*.json"))
    contenu = json.loads(rapport.read_text(encoding="utf-8"))
    assert contenu["fiches_ok"] == 1 and contenu["temperature"] == 0.0  # évaluation reproductible


def test_problemes_frequents_dans_le_resume(tmp_path):
    con = _con(tmp_path)
    long = " ".join(["mot"] * 14)
    llm = FauxLLM(reponse(hook=long), "Un nom grec venu de très loin")
    rapport = evaluer(con, llm, ["Alexandre"])
    assert rapport["fiches_ok"] == 1
    texte = resume(rapport)
    assert "Problèmes fréquents (tous essais) :" in texte
    assert "1 × accroche trop longue (N mots, maximum N)" in texte
