# Changelog

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions sémantiques.

## [0.19.0] - 2027-01-01
### Changé
- Les sources d'appoint sont masquées au modèle quand une source principale donne un sens.
- SearXNG : délais plus longs, moteurs supplémentaires.

## [0.18.0] - 2026-12-31
### Changé
- Un sens écrit sans guillemets est reconnu ; nouvel essai si seul Super Prénom est cité alors
  qu'une source principale donne un sens.

## [0.17.0] - 2026-12-31
### Ajouté
- Recherche web d'appoint (`onomalab.ingest.web`), qui respecte robots.txt et TDMRep.

## [0.16.0] - 2026-12-30
### Changé
- Prompt `fiche-v5` : un seul sens par signification, nouvel essai s'il en réunit deux.
- Alerte quand le sens ne vient que de la source d'appoint.

## [0.15.0] - 2026-12-29
### Changé
- LM Studio : `--sans-raisonnement` et `--raisonnement` envoient `reasoning_effort`.
### Corrigé
- Identifiants d'extraits retirés des alertes.

## [0.14.1] - 2026-12-29
### Corrigé
- Yonge : tableaux et phrases hors sujet écartés ; source d'appoint.
- Une page Wikipedia anglaise sans origine ne compte plus comme source.

## [0.14.0] - 2026-12-29
### Ajouté
- Sources Wikipedia EN et livres en texte brut (`onomalab.ingest.texte`).
- `--raisonnement` pour Gemma 4.
### Corrigé
- Moins de fausses divergences (formes apparentées, latin et grec de transmission).

## [0.13.0] - 2026-12-27
### Ajouté
- Signalement des origines divergentes entre sources (relecture et `onomalab.qa.divergences`).

## [0.12.0] - 2026-12-27
### Corrigé
- Astérisques et crochets vides retirés des textes des fiches.

## [0.11.2] - 2026-12-27
### Ajouté
- Profil de découpage `tanet` (rubrique Étymologie seulement).

## [0.11.1] - 2026-12-27
### Ajouté
- Profil de découpage `hanks`.

## [0.11.0] - 2026-12-27
### Ajouté
- Belèze et sources privées (`prive-`) : les fiches concernées sont marquées « ne pas publier ».
- Extraction de livres : deux colonnes, tolérance d'espacement, un extrait par prénom.

## [0.10.2] - 2026-12-26
### Changé
- Relecture : les fiches les mieux recoupées passent en premier.

## [0.10.1] - 2026-12-26
### Corrigé
- Relecture : la page explique pourquoi la validation est bloquée.

## [0.10.0] - 2026-12-26
### Ajouté
- Source d'appoint Super Prénom ; le livre de Ferrière peut porter une signification sans guillemets.
### Changé
- Jusqu'à 10 extraits par fiche.

## [0.9.1] - 2026-12-26
### Corrigé
- Extraction de livre : bornes de pages (`--debut`, `--fin`), arrêt à l'article d'un prénom hors liste.

## [0.9.0] - 2026-12-26
### Ajouté
- Extraction d'un dictionnaire de prénoms en PDF (`onomalab.ingest.livre`).
- Import de l'export Behind the Name (`onomalab.ingest.btn`), genre et formes liées seulement.
### Corrigé
- Une page Wikipédia sans indication d'origine ne compte plus comme source.

## [0.8.0] - 2026-12-26
### Ajouté
- Sources de recoupement Wikipédia FR et Wiktionary EN (`onomalab.ingest.wikimedia`).
- Relecture : validation bloquée sur une source unique, bouton pour annuler la dernière décision.

## [0.7.0] - 2026-12-26
### Ajouté
- `python -m onomalab.qa.revue` : validation humaine des fiches en page locale.

## [0.6.1] - 2026-12-24
### Corrigé
- Une origine, une anecdote ou une accroche qui affirme un sens absent de tous les extraits est refusée.

## [0.6.0] - 2026-12-24
### Ajouté
- `onomalab-fiche --tous` : mode lot vers `fiches.jsonl`, avec reprise et arrêt si le fournisseur est en erreur.

## [0.5.6] - 2026-12-24
### Changé
- Une signification sans sens entre guillemets est mise à `null` par le code (avec alerte) au lieu de faire refuser la fiche.
- `onomalab-eval` affiche les fiches au premier essai et les significations retirées.

## [0.5.5] - 2026-12-24
### Corrigé
- Une signification n'est acceptée que si un extrait cité donne un sens entre guillemets (« terre », « cerf »). Constat sur 6 prénoms : mistral a écrit « défenseur des hommes » pour Alexandre alors qu'aucun extrait ne le dit, gemma-3 et mistral ont tiré le sens de Léa d'une phrase du Wiktionnaire consacrée à Léo. Ces fiches sont maintenant refusées et le modèle est renvoyé vers `null`.
- Une signification citant un identifiant vide (`['']`) renvoie une consigne claire (« mets null ») au lieu d'un échec répété.
- Message de réponse tronquée : cause possible = boucle de répétition à température 0, pas seulement le raisonnement (qwen2.5:7b, 1 500 tokens atteints sans fin de JSON).
- Prompt `fiche-v4`.
### Ajouté
- `onomalab-eval` : débit approximatif en tokens par seconde.

## [0.5.4] - À dater au tag
### Corrigé
- Accroche trop longue ou banale : réparée par un appel court (l'accroche seule) au lieu de regénérer toute la fiche. Constat sur 6 prénoms avec gemma-3-12b : 2 refus sur 6 et 2,5 essais en moyenne, tous causés par des accroches de 12 à 14 mots.
- Prompt `fiche-v3` : accroche visée à 8 mots (limite à 11) ; un sens entre guillemets donné pour le mot d'origine compte comme signification (2 significations manquées sur 6 alors qu'une glose existait).
- Appel sans schéma : plus de contrainte JSON en mode `json_object`.
### Ajouté
- Historique des problèmes de chaque essai (journal et rapport d'évaluation) et « problèmes fréquents » dans le résumé de `onomalab-eval`.

## [0.5.3] - À dater au tag
### Ajouté
- `onomalab-eval` : détail des fiches refusées (raison et premier problème) dans le résumé, rapports horodatés (plus d'écrasement entre deux essais du même jour), température 0 par défaut pour la reproductibilité.
- Option `--temperature` pour `onomalab-fiche` et `onomalab-eval`.

## [0.5.2] - À dater au tag
### Corrigé
- Réponse tronquée (plafond `--max-tokens` atteint, souvent par un modèle à raisonnement) ou réponse vide avec seulement le raisonnement : message explicite et arrêt immédiat au lieu de 3 essais inutiles ; les tokens consommés sont comptés.
### Ajouté
- `--sans-raisonnement` (Ollama) pour désactiver le raisonnement ; la raison de fin de génération est enregistrée dans l'usage du client.

## [0.5.1] - À dater au tag
### Corrigé
- Prompt `fiche-v2` : l'origine est obligatoire dans la sortie du modèle (3 refus à tort sur 6 lors du premier essai réel), accroche précise exigée.
- Identifiants d'extraits retirés des textes ; accroches banales (« Découvrez », « Plongez », « fascinant ») refusées par `verifier_fiche`.
- `pyproject.toml` : licence en expression SPDX (l'ancienne forme est dépréciée).
### Ajouté
- Journal : tokens générés, réponse brute en cas de refus ; option `--max-tokens`.
- `onomalab-eval` : évaluation d'un modèle sur un lot de prénoms (refus, significations inventées ou manquées, essais, durée, tokens), rapports comparables entre modèles.

## [0.5.0] - À dater au tag
### Ajouté
- Génération de fiches (`onomalab-fiche`) avec Ollama, LM Studio, OpenAI ou tout serveur compatible ; commandes `--lister` et `--dry-run`.
- Contexte assemblé par le code (genre et popularité INSEE, extraits, titre exact en premier) ; le modèle ne cite que des identifiants d'extraits.
- Refus plutôt qu'invention : « non attesté » sans extrait au titre exact, origine absente ou genre inconnu ; confiance `debattu` imposée par le code si un extrait est incertain.
- Nouvelle tentative avec la liste des problèmes quand une fiche échoue aux contrôles ; journal JSONL des exécutions.
### Modifié
- `signification` devient optionnelle dans `FichePrenom` (absente des sources : `null` et alerte).
### Remarque
- Clients testés contre un faux serveur local uniquement ; à valider sur de vrais fournisseurs.

## [0.4.0] - À dater au tag
### Ajouté
- `Extrait` et index DuckDB des extraits citables (`indexer_extraits`, `chercher`, `textes_par_id`).
- Porte de licence : indexation refusée si la source n'est pas déclarée ou pas `verifie` dans `pack.yaml`.
- Extraction des étymologies de prénoms du Wiktionnaire (wikitext, dump XML ou bz2) : commande `onomalab-wikt`.
- Script `scripts/telecharger_echantillons_wiktionnaire.py` pour valider le parseur sur de vrais échantillons.
- Voie « HTML rendu » (`onomalab-wikt --format html`) : lit le texte déjà développé par le Wiktionnaire (modèles étyl, étylp, date, siècle…), plus fidèle que le wikitext.
- Champ `fiable` : un extrait dont des modèles à contenu n'ont pas pu être rendus est marqué non fiable et n'est jamais indexé.
- Voie HTML : une entrée par type de mot (seules les entrées « Prénom » sont gardées ; nom commun, nom propre, nom de famille sont écartés), phrases « Étymologie manquante » et « (Date à préciser) » retirées, citations d'ouvrages écartées.
- Import d'exports Wikidata (JSON) : prénoms (genre, langues, écritures) et relations, avec séparation « équivalents d'autres langues » / « version de l'autre genre » (commande `onomalab-wikidata`).
- Wikidata : libellés dans d'autres langues (copies du libellé français écartées), recherche par forme normalisée (Yanis retrouve « Yánis »), fusion de plusieurs exports.
- Sélection des prénoms : titres du Wiktionnaire croisés avec la popularité INSEE (`onomalab-selection`), avec la liste des prénoms très donnés sans page Wiktionnaire.
- Scripts : liste des prénoms français du Wiktionnaire (API), téléchargement des pages en reprise automatique.
- Sélection : graphies d'un même prénom regroupées (André/Andre, Louis/Louïs : naissances comptées une fois), option `--depuis` (naissances récentes) et `--avec-manquants` (prénoms très donnés sans titre).
- Liste du Wiktionnaire : sous-catégories d'origine (arabes, anglais, grecs…) en plus des trois catégories de genre.
- Voie HTML : étiquettes d'entrée généralisées (« (Île) », « (Nom propre 2) »), marqueurs « à préciser » retirés, renvois `[1]` retirés, marqueurs d'incertitude (« étymologie obscure », « à vérifier »…) consignés dans `notes`.
- Lecture tolérante au BOM (fichiers écrits par PowerShell 5.1), doublons retirés dans les marqueurs d'incertitude, résumé de qualité dans l'aperçu (glose, extraits courts, incertains), titre exact en premier dans `chercher`.
- Licence du Wiktionnaire relevée sur sa page Copyright : CC BY-SA 4.0 non transposée.
- `onomalab-wikt` : `--resume` (sans le détail), `--rapport` (écrit un fichier UTF-8, évite les erreurs d'encodage de PowerShell), liste des pages sans extrait prénom et des extraits sans glose. Toutes les commandes forcent la sortie UTF-8.
### Validation
- Parseur wikitext : essai sur 10 vraies pages, phrases tronquées (« Du, emprunté au. ») ; conservé uniquement avec le blocage `fiable`.
- Voie HTML : validée sur 10 vraies pages du Wiktionnaire (9 prénoms, 1 témoin négatif).

## [0.3.1] - À dater au tag
### Corrigé
- Le chargeur INSEE reconnaît le format de l'édition 2026 du fichier national (sexe, prenom, periode, valeur, rang)
  en plus de l'ancien (sexe, preusuel, annais, nombre) ; v0.3.0 échouait sur le vrai fichier.
- Les lignes sans effectif numérique sont écartées au lieu de faire échouer le chargement.

## [0.3.0] - À dater au tag
### Ajouté
- Ingestion du Fichier des prénoms INSEE dans DuckDB (commande `onomalab-insee`).
- `popularite()` : année du pic et total de naissances (alias additionnables, filtre par sexe).
### Modifié
- Le rendu vidéo (Remotion) ne fait plus partie du projet : dossier `video/` supprimé.
- Le pack `arabe` (fichier vide) est retiré de ce dépôt.

## [0.2.0] - À dater au tag
### Ajouté
- Schéma `FichePrenom` (sources obligatoires, niveau de confiance, graphie, accroche).
- Configuration des packs (`PackConfig`) et 5 packs initiaux (français, amazigh, hébreu, turc, perse).
- Normalisation des prénoms et table d'alias.
- Contrôles qualité : copie de plus de 10 mots consécutifs, sources inconnues, accroche, alertes.

## [0.1.0] - À dater au tag
### Ajouté
- Squelette du dépôt : arborescence, CI, pre-commit, licences, documentation.
