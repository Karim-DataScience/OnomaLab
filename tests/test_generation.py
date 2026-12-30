import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from onomalab.generate import ErreurLLM, creer_client, produire_fiche
from onomalab.generate.cli import main
from onomalab.generate.contexte import construire_contexte, genre_insee
from onomalab.generate.llm import aplatir_schema, extraire_json
from onomalab.generate.pipeline import Journal, SortieLLM, construire_messages
from onomalab.ingest import charger_insee, connecter
from onomalab.rag import Extrait, indexer_extraits
from onomalab.schema import PackConfig

CSV = """sexe;prenom;periode;valeur
1;ALEXANDRE;2000;5000
1;ALEXANDRE;2005;6000
2;ALEXANDRE;2005;20
2;CLARA;2010;4000
1;CAMILLE;2010;1000
2;CAMILLE;2010;1500
2;CHLOE;2010;3000
"""
ID_ALEX = "wiktionnaire-fr:Alexandre#1"
TEXTE_ALEX = "Du latin Alexander, emprunté au grec ancien Ἀλέξανδρος, Aléxandros."


def _extrait(titre, texte, notes="", idx=1):
    return Extrait(
        extrait_id=f"wiktionnaire-fr:{titre}#{idx}",
        source_id="wiktionnaire-fr",
        pack="francais",
        prenom=titre,
        texte=texte,
        livre="Wiktionnaire",
        auteur="Contributeurs du Wiktionnaire",
        annee=2026,
        page=titre,
        licence="CC BY-SA 4.0",
        notes=notes,
    )


def _pack():
    return PackConfig.model_validate(
        {
            "id": "francais",
            "compte": "MonPrénomFrançais",
            "langue": "Français",
            "sources": [
                {
                    "id": "wiktionnaire-fr",
                    "nom": "Wiktionnaire",
                    "type": "dictionnaire_en_ligne",
                    "statut": "verifie",
                    "licence": "CC BY-SA 4.0",
                }
            ],
        }
    )


def _base(tmp_path, extraits=None):
    csv = tmp_path / "nat.csv"
    csv.write_text(CSV, encoding="utf-8")
    con = connecter(tmp_path / "t.duckdb")
    charger_insee(con, csv)
    extraits = extraits if extraits is not None else [_extrait("Alexandre", TEXTE_ALEX)]
    indexer_extraits(con, extraits, _pack())
    return con


def reponse(texte="Un prénom venu du latin, repris du grec ancien.", ids=(ID_ALEX,), **kw):
    return json.dumps(
        {
            "origine": {
                "texte": texte,
                "extrait_ids": list(ids),
                "confiance": kw.get("confiance", "atteste"),
            },
            "signification": kw.get("signification"),
            "anecdote": None,
            "accroche_hook": kw.get("hook", "Un prénom de conquérant venu de la Grèce antique"),
            "alertes": [],
        },
        ensure_ascii=False,
    )


class FauxLLM:
    fournisseur = "faux"
    modele = "faux-1"

    def __init__(self, *reponses):
        self.reponses = list(reponses)
        self.appels = []

    def generer(self, messages, schema=None):
        self.appels.append([dict(m) for m in messages])
        return self.reponses.pop(0) if len(self.reponses) > 1 else self.reponses[0]

    def lister_modeles(self):
        return []


# ---------- pipeline
def test_fiche_complete(tmp_path):
    con = _base(tmp_path)
    res = produire_fiche(con, "Alexandre", FauxLLM(reponse()))
    assert res.ok and res.tentatives == 1
    f = res.fiche
    assert f.genre == "M"  # déduit de l'INSEE, pas du modèle
    assert f.popularite.pic_annee == 2005 and f.popularite.total_naissances == 11020
    assert f.origine.sources[0].extrait_id == ID_ALEX
    assert f.signification is None
    assert "signification non attestée dans les sources" in f.alertes
    assert any(a.startswith("source unique") for a in f.alertes)


def test_signification_fournie(tmp_path):
    avec_glose = _extrait("Alexandre", "Du latin Alexander (« défenseur des hommes »).")
    con = _base(tmp_path, [avec_glose])
    sig = {"texte": "Celui qui repousse.", "extrait_ids": [ID_ALEX], "confiance": "atteste"}
    res = produire_fiche(con, "Alexandre", FauxLLM(reponse(signification=sig)))
    assert res.ok and res.fiche.signification.texte == "Celui qui repousse."
    assert "signification non attestée dans les sources" not in res.fiche.alertes


def test_signification_sans_glose_retiree_sans_nouvel_essai(tmp_path):
    """Aucun sens entre guillemets dans les extraits : le code met null, la fiche est gardée."""
    con = _base(tmp_path)
    sig = {"texte": "Défenseur des hommes.", "extrait_ids": [ID_ALEX], "confiance": "atteste"}
    llm = FauxLLM(reponse(signification=sig))
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.tentatives == 1 and res.fiche.signification is None
    assert res.signification_retiree and len(llm.appels) == 1
    assert any("retirée par le code" in a for a in res.fiche.alertes)


def test_signification_mal_citee_reessayee_puis_retiree(tmp_path):
    """Un sens existe mais le modèle cite l'autre extrait : on réessaie, puis on retire."""
    extraits = [
        _extrait("Alexandre", TEXTE_ALEX),
        _extrait("Alexandre", "Formé d'un mot signifiant « homme ».", idx=2),
    ]
    con = _base(tmp_path, extraits)
    sig = {"texte": "Un sens inventé.", "extrait_ids": [ID_ALEX], "confiance": "atteste"}
    llm = FauxLLM(*[reponse(signification=sig)] * 3)
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.tentatives == 3 and res.signification_retiree
    assert "aucun extrait cité ne donne un sens" in llm.appels[1][-1]["content"]


def test_incertitude_force_le_doute(tmp_path):
    con = _base(
        tmp_path,
        [
            _extrait(
                "Alexandre", TEXTE_ALEX, "texte rendu (HTML) ; incertitude : étymologie obscure"
            )
        ],
    )
    res = produire_fiche(con, "Alexandre", FauxLLM(reponse(confiance="atteste")))
    assert res.ok
    assert res.fiche.origine.confiance == "debattu"
    assert "sources incertaines : étymologie obscure" in res.fiche.alertes


def test_id_inconnu_puis_correction(tmp_path):
    con = _base(tmp_path)
    llm = FauxLLM(reponse(ids=("inventé",)), reponse())
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.tentatives == 2
    retour = llm.appels[1][-1]["content"]
    assert "identifiants d'extrait inconnus" in retour and ID_ALEX in retour


def test_copie_refusee_apres_les_essais(tmp_path):
    long = "un deux trois quatre cinq six sept huit neuf dix onze douze"
    con = _base(tmp_path, [_extrait("Alexandre", long)])
    llm = FauxLLM(reponse(texte=long))
    res = produire_fiche(con, "Alexandre", llm, essais=2)
    assert not res.ok and res.tentatives == 2
    assert res.raison == "contrôles non satisfaits"
    assert "copie de 12 mots" in res.problemes[0]
    assert len(llm.appels) == 2


def test_json_invalide_puis_valide(tmp_path):
    con = _base(tmp_path)
    res = produire_fiche(con, "Alexandre", FauxLLM("pas du json", reponse()))
    assert res.ok and res.tentatives == 2


def test_accroche_trop_longue_reparee_sans_regenerer(tmp_path):
    con = _base(tmp_path)
    long = " ".join(["mot"] * 14)
    llm = FauxLLM(reponse(hook=long), "« Un nom grec venu de très loin »")
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.tentatives == 1  # un seul essai complet
    assert res.fiche.accroche_hook == "Un nom grec venu de très loin"
    assert len(llm.appels) == 2  # la fiche, puis la réparation de l'accroche seule
    assert "Accroche à corriger" in llm.appels[1][-1]["content"]
    assert any("accroche trop longue (14 mots" in h for h in res.historique)


def test_accroche_banale_reparee(tmp_path):
    con = _base(tmp_path)
    llm = FauxLLM(reponse(hook="Découvrez le prénom Alexandre"), "Le conquérant venu de Grèce")
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.fiche.accroche_hook == "Le conquérant venu de Grèce"
    assert any("banale" in h for h in res.historique)


def test_reparation_impossible_retombe_sur_un_nouvel_essai(tmp_path):
    con = _base(tmp_path)
    long = " ".join(["mot"] * 14)
    llm = FauxLLM(reponse(hook=long), long, long, reponse())
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.tentatives == 2 and len(llm.appels) == 4
    assert any(h.startswith("essai 1 :") for h in res.historique)


def test_aucun_extrait_pas_d_appel(tmp_path):
    con = _base(tmp_path)
    llm = FauxLLM(reponse())
    res = produire_fiche(con, "Clara", llm)
    assert not res.ok and res.raison.startswith("non attesté : aucun extrait")
    assert llm.appels == []


def test_graphie_voisine_seule_refusee(tmp_path):
    con = _base(tmp_path, [_extrait("Chloe", "Du latin Chloe.")])
    llm = FauxLLM(reponse())
    res = produire_fiche(con, "Chloé", llm)
    assert not res.ok and "titre exact" in res.raison and llm.appels == []


def test_origine_nulle_refusee_par_le_schema(tmp_path):
    con = _base(tmp_path)
    vide = json.dumps(
        {"origine": None, "signification": None, "anecdote": None, "accroche_hook": "x"}
    )
    llm = FauxLLM(vide, reponse())
    res = produire_fiche(con, "Alexandre", llm)
    assert res.ok and res.tentatives == 2  # le modèle doit rédiger l'origine
    assert "origine" in llm.appels[1][-1]["content"]


def test_identifiants_retires_des_textes(tmp_path):
    con = _base(tmp_path)
    texte = f"Issu du latin Alexander ({ID_ALEX}) , il vient du grec ancien {ID_ALEX}."
    res = produire_fiche(con, "Alexandre", FauxLLM(reponse(texte=texte)))
    assert res.ok
    assert res.fiche.origine.texte == "Issu du latin Alexander, il vient du grec ancien."
    assert "wiktionnaire-fr" not in res.fiche.origine.texte


def test_tokens_et_brut_dans_le_journal(tmp_path):
    con = _base(tmp_path)
    journal = Journal(tmp_path / "runs.jsonl")

    class Compteur(FauxLLM):
        dernier_usage = {"prompt": 100, "completion": 42}

    ok = produire_fiche(con, "Alexandre", Compteur(reponse()), journal=journal)
    assert ok.tokens_sortie == 42
    echec = produire_fiche(con, "Alexandre", Compteur("pas du json"), essais=2, journal=journal)
    assert echec.tokens_sortie == 84
    lignes = [json.loads(x) for x in (tmp_path / "runs.jsonl").read_text("utf-8").splitlines()]
    assert lignes[0]["tokens_sortie"] == 42 and "brut" not in lignes[0]
    assert lignes[1]["brut"] == "pas du json"


def test_cite_une_graphie_voisine_refuse(tmp_path):
    exacts = _extrait("Clément", "Du latin Clemens; voir clément.")
    voisin = _extrait("Clement", "Nom anglais Clement.")
    con = _base(tmp_path, [exacts, voisin])
    llm = FauxLLM(reponse(ids=(voisin.extrait_id,)), reponse(ids=(exacts.extrait_id,)))
    # le prénom Clément n'est pas dans le CSV : on ajoute ses naissances
    con.execute("INSERT INTO naissances VALUES ('M', 'CLEMENT', 'clement', 2010, 900)")
    res = produire_fiche(con, "Clément", llm)
    assert res.ok and res.tentatives == 2
    assert "titre_exact est false" in llm.appels[1][-1]["content"]


def test_genre_par_repartition(tmp_path):
    con = _base(tmp_path)
    assert genre_insee(con, "Alexandre") == "M"
    assert genre_insee(con, "Clara") == "F"
    assert genre_insee(con, "Camille") == "Mixte"
    assert genre_insee(con, "Inconnu") is None


def test_contexte_titre_exact_en_premier(tmp_path):
    con = _base(tmp_path, [_extrait("Chloe", "a"), _extrait("Chloé", "b")])
    ctx = construire_contexte(con, "Chloé")
    assert [e.prenom for e in ctx.extraits] == ["Chloé", "Chloe"]
    messages = construire_messages(ctx)
    assert '"titre_exact": true' in messages[1]["content"]


def test_journal(tmp_path):
    con = _base(tmp_path)
    journal = Journal(tmp_path / "runs" / "runs.jsonl")
    produire_fiche(con, "Alexandre", FauxLLM(reponse()), journal=journal)
    ligne = json.loads((tmp_path / "runs" / "runs.jsonl").read_text(encoding="utf-8"))
    assert ligne["ok"] and ligne["modele"] == "faux-1" and ligne["prompt"] == "fiche-v4"
    assert ligne["extraits"] == [ID_ALEX]


# ---------- utilitaires
def test_extraire_json():
    assert extraire_json('<think>réflexion {x}</think>\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ErreurLLM):
        extraire_json("rien")
    with pytest.raises(ErreurLLM):
        extraire_json("{pas json")


def test_schema_sans_ref():
    s = aplatir_schema(SortieLLM.model_json_schema())
    assert "$ref" not in json.dumps(s) and "$defs" not in s
    assert set(s["required"]) >= {"origine", "signification", "anecdote", "accroche_hook"}


def test_creer_client(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ErreurLLM, match="OPENAI_API_KEY"):
        creer_client("openai", "gpt")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert creer_client("openai", "gpt").cle == "sk-test"
    with pytest.raises(ValueError, match="--url"):
        creer_client("compatible", "m")
    with pytest.raises(ValueError, match="mode JSON"):
        creer_client("lmstudio", "m", mode_json="xml")
    assert creer_client("lmstudio", "m").url == "http://localhost:1234/v1"
    assert creer_client("ollama", "m").url == "http://localhost:11434"


# ---------- clients HTTP contre un faux serveur local
class _Serveur:
    def __init__(self, contenu):
        self.requetes = []
        self.statut = 200
        self.fin = "stop"
        self.raisonnement = None
        outer = self

        class H(BaseHTTPRequestHandler):
            def _repondre(self, corps):
                octets = json.dumps(corps).encode("utf-8")
                self.send_response(outer.statut)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(octets)))
                self.end_headers()
                self.wfile.write(octets)

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                outer.requetes.append(
                    (self.path, json.loads(self.rfile.read(n)), dict(self.headers))
                )
                if self.path.endswith("/api/chat"):
                    self._repondre(
                        {"message": {"content": contenu}, "done_reason": outer.fin, "eval_count": 7}
                    )
                else:
                    message = {"content": contenu}
                    if outer.raisonnement:
                        message = {"content": "", "reasoning_content": outer.raisonnement}
                    self._repondre(
                        {
                            "choices": [{"message": message, "finish_reason": outer.fin}],
                            "usage": {"prompt_tokens": 50, "completion_tokens": 7},
                        }
                    )

            def do_GET(self):
                outer.requetes.append((self.path, None, dict(self.headers)))
                if self.path.endswith("/api/tags"):
                    self._repondre({"models": [{"name": "qwen3:8b"}]})
                else:
                    self._repondre({"data": [{"id": "google/gemma-4-12b-qat"}]})

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def fermer(self):
        self.srv.shutdown()


@pytest.fixture
def serveur():
    s = _Serveur(reponse())
    yield s
    s.fermer()


def test_max_tokens_et_usage(serveur):
    c = creer_client("ollama", "m", serveur.url, max_tokens=300)
    c.generer([{"role": "user", "content": "x"}])
    assert serveur.requetes[-1][1]["options"]["num_predict"] == 300
    c = creer_client("lmstudio", "m", serveur.url + "/v1", max_tokens=250)
    c.generer([{"role": "user", "content": "x"}])
    assert serveur.requetes[-1][1]["max_tokens"] == 250
    assert c.dernier_usage == {"prompt": 50, "completion": 7, "fin": "stop"}


def test_client_ollama(serveur):
    c = creer_client("ollama", "qwen3:8b", serveur.url)
    schema = {"type": "object"}
    assert extraire_json(c.generer([{"role": "user", "content": "x"}], schema))
    chemin, charge, _ = serveur.requetes[0]
    assert chemin == "/api/chat" and charge["format"] == schema and charge["stream"] is False
    assert charge["options"]["temperature"] == 0.2
    assert c.lister_modeles() == ["qwen3:8b"]


def test_client_openai_compatible_modes(serveur, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    c = creer_client("openai", "gpt", serveur.url + "/v1")
    c.generer([{"role": "user", "content": "x"}], {"type": "object"})
    chemin, charge, entetes = serveur.requetes[-1]
    assert chemin == "/v1/chat/completions"
    assert charge["response_format"]["type"] == "json_schema"
    assert entetes["Authorization"] == "Bearer sk-test"

    c = creer_client("lmstudio", "m", serveur.url + "/v1", mode_json="aucun")
    c.generer([{"role": "user", "content": "x"}], {"type": "object"})
    _, charge, entetes = serveur.requetes[-1]
    assert "response_format" not in charge and "Authorization" not in entetes

    c = creer_client("lmstudio", "m", serveur.url + "/v1", mode_json="json_object")
    c.generer([{"role": "user", "content": "x"}], {"type": "object"})
    assert serveur.requetes[-1][1]["response_format"] == {"type": "json_object"}
    c.generer([{"role": "user", "content": "x"}])  # appel court sans schéma : texte libre
    assert "response_format" not in serveur.requetes[-1][1]
    assert c.lister_modeles() == ["google/gemma-4-12b-qat"]


def test_erreur_http(serveur):
    serveur.statut = 500
    c = creer_client("lmstudio", "m", serveur.url + "/v1")
    with pytest.raises(ErreurLLM, match="HTTP 500"):
        c.generer([{"role": "user", "content": "x"}])


def test_fournisseur_injoignable():
    c = creer_client("ollama", "m", "http://127.0.0.1:9", delai=2)
    with pytest.raises(ErreurLLM, match="connexion impossible"):
        c.generer([{"role": "user", "content": "x"}])


def test_fournisseur_en_erreur_ne_boucle_pas(tmp_path):
    con = _base(tmp_path)
    res = produire_fiche(
        con, "Alexandre", creer_client("ollama", "m", "http://127.0.0.1:9", delai=2)
    )
    assert not res.ok and res.raison == "fournisseur en erreur" and res.tentatives == 1


# ---------- CLI
def test_cli_dry_run(tmp_path, capsys):
    _base(tmp_path).close()
    main(["--prenom", "Alexandre", "--db", str(tmp_path / "t.duckdb"), "--dry-run"])
    sortie = capsys.readouterr().out
    assert "[system]" in sortie and ID_ALEX in sortie and "genre : M" in sortie


def test_cli_de_bout_en_bout(tmp_path, capsys, serveur):
    _base(tmp_path).close()
    main(
        [
            "--prenom", "Alexandre", "Clara",
            "--fournisseur", "compatible", "--url", serveur.url + "/v1", "--modele", "x",
            "--db", str(tmp_path / "t.duckdb"),
            "--sortie", str(tmp_path / "fiches"),
            "--journal", str(tmp_path / "runs.jsonl"),
        ]
    )  # fmt: skip
    sortie = capsys.readouterr().out
    assert "OK   Alexandre" in sortie and "REFUSÉ Clara" in sortie
    assert "1/2 fiches écrites" in sortie
    fiche = json.loads((tmp_path / "fiches" / "Alexandre.json").read_text(encoding="utf-8"))
    assert fiche["genre"] == "M" and fiche["popularite"]["pic_annee"] == 2005
    assert len((tmp_path / "runs.jsonl").read_text(encoding="utf-8").splitlines()) == 2


def test_cli_lister(capsys, serveur):
    main(["--fournisseur", "lmstudio", "--url", serveur.url + "/v1", "--lister"])
    assert "google/gemma-4-12b-qat" in capsys.readouterr().out


def test_reponse_tronquee_detectee(serveur):
    serveur.fin = "length"
    for c in (
        creer_client("lmstudio", "m", serveur.url + "/v1", max_tokens=800),
        creer_client("ollama", "m", serveur.url, max_tokens=800),
    ):
        with pytest.raises(ErreurLLM, match="tronquée"):
            c.generer([{"role": "user", "content": "x"}])
        assert c.dernier_usage["completion"] == 7


def test_raisonnement_seul_detecte(serveur):
    serveur.raisonnement = "Je réfléchis longuement..."
    c = creer_client("lmstudio", "m", serveur.url + "/v1")
    with pytest.raises(ErreurLLM, match="raisonnement"):
        c.generer([{"role": "user", "content": "x"}])


def test_pipeline_s_arrete_net_si_tronque(tmp_path, serveur):
    serveur.fin = "length"
    con = _base(tmp_path)
    c = creer_client("lmstudio", "m", serveur.url + "/v1", max_tokens=800)
    res = produire_fiche(con, "Alexandre", c, essais=3)
    assert not res.ok and res.tentatives == 1  # réessayer ne changerait rien
    assert res.raison == "réponse tronquée ou vide" and res.tokens_sortie == 7


def test_sans_raisonnement_ollama_seulement(serveur):
    c = creer_client("ollama", "m", serveur.url, sans_raisonnement=True)
    c.generer([{"role": "user", "content": "x"}])
    assert serveur.requetes[-1][1]["think"] is False
    with pytest.raises(ValueError, match="Ollama"):
        creer_client("compatible", "m", url="http://x", sans_raisonnement=True)
    assert creer_client("lmstudio", "m", sans_raisonnement=True).effort == "none"


def test_temperature_transmise(serveur):
    c = creer_client("lmstudio", "m", serveur.url + "/v1", temperature=0.0)
    c.generer([{"role": "user", "content": "x"}])
    assert serveur.requetes[-1][1]["temperature"] == 0.0
    c = creer_client("ollama", "m", serveur.url, temperature=0.7)
    c.generer([{"role": "user", "content": "x"}])
    assert serveur.requetes[-1][1]["options"]["temperature"] == 0.7
