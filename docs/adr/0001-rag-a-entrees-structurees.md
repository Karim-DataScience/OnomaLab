# ADR 0001 : RAG à entrées structurées

## Contexte
Un dictionnaire de prénoms n'est pas un texte continu : découper par taille de caractères mélange les entrées.

## Décision
Une entrée de dictionnaire = un document indexé, avec métadonnées (livre, auteur, année, page, langue d'origine, pack).
Les données chiffrées sont lues dans DuckDB, jamais générées. Le LLM remplit un schéma contraint (`FichePrenom`).

## Conséquences
- Citations traçables via `extrait_id`.
- Contrôles automatiques possibles (sources, copie, accroche).
- Un travail de normalisation et d'alias est nécessaire (variantes, scripts).
