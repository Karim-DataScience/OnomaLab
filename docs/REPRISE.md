# OnomaLab : document de reprise

État au 24 décembre 2026. À téléverser dans une nouvelle discussion avec un zip du dépôt
(`git archive --format=zip --output=OnomaLab-src.zip HEAD`, sans les données).

## 1. Objectif
Produire des **fiches de prénoms sourcées** (origine, signification, accroche, popularité) pour des
comptes vidéo : MonPrénomFrançais, Amazigh, Hébreu, Turc, Perse (extension de MonPrénomArabe).
Dépôt : github.com/Karim-DataScience/OnomaLab (privé), dossier local `D:\OnomaLab`, Windows,
PowerShell 5.1, conda « base ». Remotion ne fait PAS partie de ce dépôt.

## 2. Principes (à ne pas casser)
1. Une affirmation = au moins une source (extrait indexé) et un niveau de confiance.
2. Le code décide, le modèle rédige : genre et popularité viennent de l'INSEE, les sources sont
   reconstruites par le code à partir d'identifiants, la confiance est imposée `debattu` si un
   extrait cité est incertain.
3. Refuser plutôt qu'inventer : pas d'extrait au titre exact, genre inconnu, signification sans sens
   entre guillemets « … » dans un extrait cité : refus ou `null`.
4. Tout est mesuré (`onomalab-eval`), tout est journalisé (`data/processed/runs/runs.jsonl`).
5. Licence vérifiée avant indexation (`statut: verifie` dans `packs/<pack>/pack.yaml`).

## 3. Architecture (src/onomalab)
- `schema/` : `FichePrenom` (signification optionnelle), `Affirmation`, `Graphie`, `PackConfig`.
- `normalize.py` : forme normalisée des prénoms (sans accents ; İ, ı, ş, ğ), `AliasTable`.
- `ingest/` : `insee.py` (table `naissances`), `wiktionnaire_html.py` (extraits depuis le HTML rendu),
  `wiktionnaire.py` (CLI + voie wikitext, À NE PAS UTILISER pour l'étymologie), `selection.py`,
  `wikidata.py` (importe des exports JSON ; non branché dans les fiches).
- `rag/extraits.py` : `Extrait`, index DuckDB (`extraits`), porte de licence, `chercher` (titre exact d'abord).
- `generate/` : `llm.py` (Ollama, LM Studio, OpenAI, compatible), `contexte.py`, `pipeline.py`
  (prompt `fiche-v4`, réparation d'accroche, essais), `cli.py`, `evaluation.py`.
- `qa/` : `verifier_fiche` (copie > 10 mots, extraits connus, `debattu` sans alerte, accroche banale,
  signification sans glose).
- Commandes : `onomalab-insee`, `onomalab-wikt`, `onomalab-wikidata`, `onomalab-selection`,
  `onomalab-fiche`, `onomalab-eval`. Plus de 130 tests (`pytest --basetemp=D:\tmp\onomalab_pytest`).

## 4. Chaîne de commandes (de zéro)
```powershell
onomalab-insee --csv data\raw\prenoms-2025-nat.csv
python scripts\lister_prenoms_wiktionnaire.py
onomalab-selection --titres data\raw\wiktionnaire_titres.json --depuis 2000 --top 300 --avec-manquants 30
python scripts\telecharger_echantillons_wiktionnaire.py --liste data\processed\selection_francais.txt
onomalab-wikt --source data\raw\wiktionnaire_rendu --format html
onomalab-fiche --prenom Alexandre --fournisseur ollama --modele qwen3:8b --sans-raisonnement --max-tokens 1500
onomalab-eval --auto 30 --fournisseur ollama --modele qwen3:8b --sans-raisonnement --max-tokens 1500
```
Base : `data/processed/onomalab.duckdb` (tables `naissances`, `extraits`, et `wd_*` si Wikidata importé).
`data/raw/` est ignoré par git. Le téléchargement reprend où il s'est arrêté (1 s par page).

## 5. État réel (prouvé sur tes données / seulement testé)
| Brique | État |
|---|---|
| INSEE | Prouvé : 724 645 lignes, 1900-2025 |
| Wiktionnaire HTML | Prouvé : 101 pages téléchargées, 86 extraits indexés (sur 392 titres sélectionnés) |
| Génération | Prouvé avec LM Studio et Ollama sur 6 prénoms |
| Wikidata | Importé sur quelques prénoms, non utilisé |
| OpenAI | Écrit, jamais testé |
| CI GitHub | Configurée, résultat jamais vérifié |
| Tags | v0.4.0 ; les versions 0.5.x ne sont pas taguées |

## 6. Mesures (prompt v4, 6 prénoms : Alexandre, Adam, Anne, Alain, Bernard, Léa, température 0)
| Modèle | Fiches | Essais | Durée | Inventées | Manquées |
|---|---|---|---|---|---|
| qwen3:8b Ollama, `--sans-raisonnement` | 6/6 | 1,0 | 7,2 s | 0 | 0 |
| qwen3.5:9b Ollama, `--sans-raisonnement` | 6/6 | 1,0 | 9,0 s | 0 | 2 |
| gemma-3-12b LM Studio | 6/6 | 1,33 | 14,0 s | 0 | 0 |
| gemma-4-e4b LM Studio (raisonne) | 6/6 | 1,0 | 93,5 s | 0 | 0 |
| qwen3.5-9b LM Studio (raisonne) | 0/6 | | expiration 300 s | | |
Choix provisoire : **qwen3:8b via Ollama, raisonnement coupé**. Réserve : le prompt a été réglé sur
ces 6 prénoms ; confirmer sur 30 autres et relire des fiches à la main.

### 30 prénoms (24 décembre, avant retrait automatique de la signification)
| Modèle | Fiches | Au 1er essai | Durée moyenne (max) |
|---|---|---|---|
| qwen3:8b Ollama | 19/30 | 16/30 | 8,3 à 9,5 s (41,8 s au dernier passage) |
| gemma-3-12b LM Studio | 29/30 | 20/30 | 10,5 s (61,3 s) |
Les 12 refus (11 qwen, 1 gemma) portent sur des prénoms sans aucun sens entre guillemets.
Depuis : la signification non attestée est retirée par le code. À remesurer.

## 7. Constats sur les données
- Environ 42 % des extraits ont un sens entre guillemets ; 16 pages sur 101 sans étymologie prénom
  (Robert, Luna, Anis, Amira, Livio, Loris, Tess…). La signification restera vide pour beaucoup de fiches.
- Le Wiktionnaire contient des erreurs (article « Léa » : confusion avec Léo).
- Les accents manquent dans l'INSEE : tout croise sur la forme normalisée.
- Wikidata : variantes (P460) bruitées, un même libellé peut avoir plusieurs éléments, aucune graphie
  en tifinagh ; libellés `kab` et `tr` = copies du français.

## 8. Pièges déjà rencontrés
- PowerShell 5.1 écrit du UTF-8 **avec BOM** (`Set-Content -Encoding UTF8`) : le code lit en `utf-8-sig`.
- Sortie console redirigée (`| Select-String`) : cp1252. Utiliser `--rapport fichier` ou la sortie directe.
- **Un seul moteur à la fois sur la carte (12 Go)** : `lms unload --all`, `ollama stop <modèle>`,
  `nvidia-smi`. Le serveur LM Studio doit être démarré ; il charge le modèle à la première requête.
- Modèles qui raisonnent : 7 à 10 fois plus de tokens ; `--sans-raisonnement` n'existe que pour Ollama.
- Température 0 : boucles de répétition possibles (réponse coupée au plafond de tokens).
- Disque `C:` plein : `pytest --basetemp=D:\tmp\onomalab_pytest`.
- Le parseur wikitext du Wiktionnaire est abandonné (modèles Lua) : HTML rendu seulement.

## 9. Prochaines tâches (ordre conseillé) et critères de réussite
1. **Confirmer le modèle** : `onomalab-eval --auto 30` avec qwen3:8b et gemma-3-12b ; relire 10 fiches.
   Réussi si : 0 invention, au moins 90 % de fiches au premier essai, moins de 15 s par fiche.
2. **Mode lot** : générer toutes les fiches de la sélection, écrire un `fiches.jsonl`, reprise possible.
3. **Seconde source de sens** (Wikipédia HTML rendu, puis ouvrages du domaine public via le kit
   d'extraction PDF) : même méthode que le Wiktionnaire (échantillon, aperçu, licence, index).
4. **Relecture humaine** : champ `statut` (brouillon, relu, validé), fichier de relecture, ne publier
   que le validé.
5. **Export vers les vidéos** : texte de narration (accroche, origine, sens, appel à l'action) et
   phonétique pour la voix de synthèse ; contrat de fichier à définir avec la chaîne vidéo.
6. **Packs hébreu, turc, perse, amazigh** : un par un, sources vérifiées, graphie obligatoire,
   relecture par un locuteur pour l'amazigh. Ordre conseillé : hébreu, turc, perse, amazigh.
7. **MLOps** : versionnage des données (DVC), évaluation lancée avant chaque tag, Basalt optionnel.
8. **Légal** : publier les fiches sous CC BY-SA 4.0 avec attribution du Wiktionnaire (voir `docs/legal.md`) ;
   faire valider la monétisation ; confirmer la licence INSEE.
9. **Hygiène** : tags 0.5.x, dates du CHANGELOG, README, CI verte, table d'alias, `fete_calendrier`.

## 10. Façon de travailler avec Karim
- Il exécute tout sur Windows et colle les sorties : ne rien présenter comme validé sans sortie réelle.
- Donner des commandes PowerShell complètes (`git add`, `git commit`, `git tag`, `git push`) et des
  correctifs sous forme de zip à décompresser par-dessus le dépôt.
- Dire clairement ce qui n'a pas été testé sur sa machine ; ne pas inventer de sources ni de graphies.
- Il préfère comprendre le pourquoi de chaque étape.

## 11. Message d'amorçage (à coller dans la nouvelle discussion)
« Je continue le projet OnomaLab (RAG de fiches de prénoms sourcées). Voici `docs/REPRISE.md` et un zip du
dépôt. Lis le document en entier, résume-moi l'état en dix lignes, puis propose-moi la prochaine tâche
(§ 9) avec les commandes PowerShell. Ne considère comme vérifié que ce que le tableau du § 5 marque
comme prouvé. »
