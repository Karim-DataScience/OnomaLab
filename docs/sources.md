# Sources et rôle de chacune

Chaque source a un rôle précis ; aucune n'est utilisée hors de ce rôle. Licence vérifiée avant indexation (voir `DATA_LICENSES.md`).

| Rôle | Source | Statut |
|---|---|---|
| Chiffres de popularité | INSEE, Fichier des prénoms | chargé (v0.3.1) |
| Étymologie et sens (texte) | Wiktionnaire, voie HTML rendu | validé sur 10 pages ; licence à confirmer |
| Équivalences, variantes, genre, graphies | Wikidata (SPARQL) | à explorer |
| Étymologie et sens (texte) | Ouvrages du domaine public (Gallica, Archive.org) | à choisir et à vérifier un par un |
| Étymologie et sens (texte) | Wikipédia (articles de prénoms) | à évaluer |

## Limites connues
- Le Wiktionnaire contient des erreurs : l'article « Léa » le dit « pendant masculin » de Léo alors que Léa est un prénom féminin. Une seule source ne suffit donc pas pour une affirmation affichée à l'écran.
- Wikipédia reprend souvent les mêmes ouvrages que le Wiktionnaire : deux sources du même projet ne comptent pas comme deux sources indépendantes.
