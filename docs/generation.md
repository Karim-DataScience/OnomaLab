# Génération des fiches (v0.5.0)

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
- **Refus plutôt qu'invention** : aucun extrait indexé, aucun extrait au titre exact, genre inconnu
  ou origine absente donnent « non attesté ». Une signification absente des sources reste
  `null` avec l'alerte « signification non attestée ».
- **Contrôles** : `verifier_fiche` (copie de plus de 10 mots, extraits connus, alerte si `debattu`) ;
  en cas d'échec, le modèle reçoit la liste des problèmes et retente (3 essais par défaut).
- **Journal** : une ligne JSON par exécution dans `data/processed/runs/runs.jsonl` (modèle, version
  du prompt, extraits utilisés, résultat, durée).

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
