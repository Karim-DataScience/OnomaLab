# OnomaLab

RAG **à entrées structurées** pour produire des vidéos sourcées sur l'origine et le sens des prénoms
(comptes MonPrénomFrançais, Amazigh, Hébreu, Turc, Perse).

Principe : un prénom = un objet `FichePrenom`, jamais un morceau de texte libre.
Chaque affirmation a au moins une source et un niveau de confiance ; les chiffres viennent de la base
(DuckDB), jamais du LLM ; des contrôles automatiques bloquent le passage en vidéo.

## Démarrage

```bash
python -m venv .venv && source .venv/bin/activate
make install
make check
```

## Données INSEE

```bash
onomalab-insee --csv data/raw/<fichier-national-insee>.csv
```

Crée `data/processed/onomalab.duckdb` (table `naissances`). Licence à vérifier : voir `DATA_LICENSES.md`.

## Structure

| Dossier | Rôle |
|---|---|
| `packs/<langue>/pack.yaml` | Configuration d'une langue (écritures, sources, règles) |
| `packs/_commun/aliases.yaml` | Table d'alias : variantes et graphies d'un même prénom |
| `src/onomalab/schema` | Contrats de données (fiche prénom, pack) |
| `src/onomalab/normalize.py` | Normalisation des prénoms et résolution des alias |
| `src/onomalab/ingest` | Ingestion des données (INSEE vers DuckDB) |
| `src/onomalab/generate` | Génération des fiches (Ollama, LM Studio, OpenAI) |
| `src/onomalab/rag` | Extraits indexés (une entrée = un extrait citable), porte de licence |
| `scripts/` | Utilitaires (échantillons Wiktionnaire) |
| `src/onomalab/qa` | Contrôles qualité (copie, sources, accroche) |
| `docs/` | Schéma, notes légales, décisions d'architecture (ADR) |

## Feuille de route

`v0.1.0` squelette · `v0.2.0` schéma + alias + contrôles · `v0.3.0` ingestion INSEE (DuckDB) ✔ ·
`v0.4.0` extraits + Wiktionnaire (à valider sur échantillons) · `v0.5.0` génération ✔ (docs/generation.md) · `v0.6.0` jeu d'évaluation en CI.

Voir `CHANGELOG.md`.
