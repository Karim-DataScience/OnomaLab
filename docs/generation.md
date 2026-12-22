# Génération des fiches (v0.5.1)

`onomalab-fiche` assemble le contexte d'un prénom, interroge un modèle, puis refuse toute fiche qui
ne passe pas les contrôles. Le modèle n'écrit que le texte : le code décide du reste.

## Ce que fait le code, pas le modèle
- **Genre** : déduit de la répartition des naissances par sexe dans l'INSEE (au moins 90 % d'un sexe
  pour parler de prénom M ou F, sinon Mixte).
- **Popularité** : lue dans la base INSEE (jamais écrite par le modèle).
- **Sources** : le modèle ne cite que des identifiants d'extraits ; le code reconstruit la source
  (livre, auteur, année, page). Un identifiant inconnu est refusé.
- **Confiance** : si un extrait cité porte un marqueur d'incertitude, la confiance est imposée à
  `debattu`, quoi que réponde le modèle.
- **Titre exact** : origine et signification doivent citer un extrait dont le titre est le prénom
  demandé (Clément, pas Clement).
- **Refus plutôt qu'invention** : aucun extrait indexé, aucun extrait au titre exact ou genre inconnu
  donnent « non attesté ». L'origine est obligatoire dans la sortie du modèle (les extraits sont des
  étymologies) ; seule la signification peut être `null`. Une signification absente des sources reste
  `null` avec l'alerte « signification non attestée ».
- **Texte propre** : les identifiants d'extraits que le modèle laisse dans ses phrases sont retirés.
- **Contrôles** : `verifier_fiche` (copie de plus de 10 mots, extraits connus, alerte si `debattu`,
  accroche banale : « Découvrez », « Plongez », « fascinant ») ;
  en cas d'échec, le modèle reçoit la liste des problèmes et retente (3 essais par défaut).
- **Journal** : une ligne JSON par exécution dans `data/processed/runs/runs.jsonl` (modèle, version
  du prompt, extraits utilisés, résultat, durée, tokens générés ; la réponse brute du modèle quand
  la fiche est refusée).

## Fournisseurs
| Fournisseur | Option | URL par défaut |
|---|---|---|
| Ollama | `--fournisseur ollama` | http://localhost:11434 |
| LM Studio | `--fournisseur lmstudio` | http://localhost:1234/v1 |
| OpenAI | `--fournisseur openai` | https://api.openai.com/v1 |
| Autre serveur compatible OpenAI | `--fournisseur compatible --url ...` | (obligatoire) |

- `--lister` affiche les modèles disponibles chez le fournisseur ; `--modele` prend ce nom exact.
- `--mode-json json_schema|json_object|aucun` : contrainte demandée au serveur. En cas de refus du
  serveur (erreur HTTP 400), essayer `json_object` puis `aucun` : la sortie est de toute façon
  revalidée par le code.
- **Clé OpenAI** : variable d'environnement `OPENAI_API_KEY` (ou `--cle-env AUTRE_NOM`), jamais dans
  un fichier du dépôt. Seuls le prénom et les extraits (texte CC BY-SA) sont envoyés.

## Évaluation d'un modèle
`onomalab-eval --auto 30 --fournisseur lmstudio --modele <nom>` joue le même lot de prénoms et écrit
un rapport JSON dans `data/processed/evals/`. Mesures : fiches produites, refus par raison,
**significations inventées** (une signification est donnée alors qu'aucun extrait cité n'a de glose
entre guillemets : indice d'invention, à relire), **significations manquées** (une glose existe mais
la signification est vide), essais, durée et tokens moyens. Même lot, même prompt (`PROMPT_VERSION`) :
les rapports de deux modèles sont comparables.

## Premier essai réel (v0.5.0, LM Studio, google/gemma-4-12b-qat)
- 3 fiches sur 6. Trois refus « origine absente » (Anne, Bernard, Léa) alors que leurs extraits
  donnent l'origine : le modèle avait choisi `null`. Corrigé en v0.5.1 (origine obligatoire).
- Des identifiants d'extraits dans les phrases (« … (wiktionnaire-fr:Adam#1) ») : retirés par le code.
- Accroches génériques (« Découvrez l'histoire fascinante du prénom… ») : refusées par le contrôle.
- 41 à 96 secondes par fiche : le journal enregistre maintenant les tokens générés pour savoir si
  le temps vient de la génération (raisonnement) ou du chargement du modèle. `--max-tokens` plafonne.

## Mesures réelles (LM Studio, 6 prénoms : Alexandre, Adam, Anne, Alain, Bernard, Léa)
| Modèle | Résultat | Durée | Tokens | Remarque |
|---|---|---|---|---|
| google/gemma-4-12b-qat | 1 prénom essayé : fiche produite | 141 s | 3 134 pour une fiche d'environ 300 | raisonnement : environ dix fois plus de tokens que nécessaire |
| google/gemma-3-12b (essai 1) | 3 fiches sur 6 ; refus : 3 × contrôles | 59 s en moyenne | 368 en moyenne | 2 significations manquées |
| google/gemma-3-12b (essai 2) | 3 fiches sur 6 ; refus : 2 × contrôles, 1 × fournisseur en erreur | 78 s en moyenne | 348 en moyenne | 1 signification manquée |

Aucune signification inventée dans les deux essais de gemma-3-12b. Les deux essais diffèrent
(température 0,2) : pour comparer des modèles, utiliser `onomalab-eval` (température 0).

## Dépannage
- **« aucun objet JSON dans la réponse »** avec `--max-tokens` : un modèle à raisonnement a probablement
  utilisé ses tokens à réfléchir. Depuis la v0.5.2 le message le dit (« réponse tronquée »). Essayer :
  un plafond plus haut (`--max-tokens 4000`) pour mesurer combien de tokens le modèle consomme, un
  modèle sans raisonnement, ou `--sans-raisonnement` avec Ollama.
- **Erreur HTTP 400** du serveur : essayer `--mode-json json_object`, puis `--mode-json aucun`.
- **« Espace insuffisant sur le disque »** pendant `pytest` : le disque des fichiers temporaires est
  plein (sous Windows, `C:`). Libérer de la place, ou lancer `pytest --basetemp=D:\tmp\onomalab_pytest`.

## Basalt
Basalt (SDK `basalt-sdk`) est une plateforme de gestion de prompts et de suivi des appels, pas un
fournisseur de modèle : il se place à côté du fournisseur, pas à sa place. Le prompt est pour
l'instant versionné dans le code (`PROMPT_VERSION = "fiche-v1"`) et le journal est local. Une
intégration Basalt (récupérer le prompt par son identifiant, tracer les appels) reste possible
plus tard ; elle demande un compte et une clé API. Si « Basalt » désignait le modèle
`bonsai-27b`, il fonctionne déjà via Ollama ou LM Studio.

## Limites connues
- Les clients ont été testés contre un faux serveur local, pas contre de vrais Ollama, LM Studio ou
  OpenAI : le premier essai réel sert de validation (`--lister`, puis un seul prénom).
- La qualité varie selon le modèle ; la comparaison des modèles sur un jeu de prénoms de référence
  arrive en v0.6.0.
