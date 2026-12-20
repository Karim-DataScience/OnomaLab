# Schéma de la fiche prénom

Voir `src/onomalab/schema/fiche.py`, source de vérité.

- `Source` : livre, auteur, année, page, `extrait_id` (lien vers l'extrait indexé).
- `Affirmation` : texte reformulé, au moins 1 source, `confiance` ∈ {atteste, debattu, tradition_populaire}.
- `Graphie` : écriture originale, système d'écriture, phonétique pour la synthèse vocale.
- `FichePrenom` : prénom, genre, packs, graphie, origine, signification, anecdote, accroche, données
  chiffrées (injectées par le code), alertes.

## Règles dures

1. Une affirmation sans source est refusée à la validation.
2. Packs amazigh, hébreu et perse : la graphie est obligatoire (l'écriture est l'atout visuel).
3. Accroche : 11 mots maximum.
4. Les chiffres (popularité, fête) ne viennent jamais du LLM. `total_naissances` vient de l'INSEE, arrondi au multiple de 5 : à présenter comme un ordre de grandeur.
5. Sources contradictoires : confiance `debattu` et une alerte explicite.
6. Aucune source trouvée : pas de fiche (« non attesté »).
