import json
import re
import threading
from urllib.parse import urlencode
from urllib.request import urlopen

import duckdb
import pytest

from onomalab.qa.revue import Revue, creer_serveur, empreinte
from tests.test_generation import _base


def test_revue_valide_une_fiche_par_le_navigateur(tmp_path):
    _base(tmp_path).close()
    fiche = {"prenom": "Alexandre", "accroche_hook": "<b>x", "origine": {"texte": "Du grec."}}
    (tmp_path / "fiches.jsonl").write_text(json.dumps({"fiche": fiche}) + "\n", encoding="utf-8")
    revue = Revue(tmp_path, tmp_path / "t.duckdb")
    with pytest.raises(ValueError, match="source unique"):
        revue.decider(empreinte(fiche), "validee")
    with duckdb.connect(str(tmp_path / "t.duckdb")) as con:
        con.execute(
            "INSERT INTO extraits "
            "SELECT * REPLACE ('autre:Alexandre#1' AS extrait_id) FROM extraits"
        )
    serveur = creer_serveur(revue, port=0)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{serveur.server_port}/"
    try:
        page = urlopen(url).read().decode()
        assert "validation bloquée" not in page
        assert "&lt;b&gt;x" in page and "Du latin Alexander" in page
        champs = dict(re.findall(r'name="(jeton|cle)" value="(\w+)"', page))
        apres = urlopen(url, urlencode({**champs, "decision": "validee"}).encode()).read()
    finally:
        serveur.shutdown()
        serveur.server_close()
    assert "Relecture terminée" in apres.decode()
    assert "Alexandre" in (tmp_path / "validees.jsonl").read_text(encoding="utf-8")
    revue.annuler()
    assert revue.suivante() and not (tmp_path / "validees.jsonl").read_text(encoding="utf-8")
