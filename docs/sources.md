# Sources et rôle de chacune

Chaque source a un rôle précis ; aucune n'est utilisée hors de ce rôle. Licence vérifiée avant indexation (voir `DATA_LICENSES.md`).

| Rôle | Source | Statut |
|---|---|---|
| Chiffres de popularité | INSEE, Fichier des prénoms | chargé (v0.3.1) |
| Étymologie et sens (texte) | Wiktionnaire, voie HTML rendu | validé sur 10 pages ; licence à confirmer |
| Équivalents d'autres langues, genre | Wikidata (SPARQL) | exploré sur 5 prénoms ; import en place (relations bruitées, à relire) |
| Étymologie et sens (texte) | Ouvrages du domaine public (Gallica, Archive.org) | à choisir et à vérifier un par un |
| Étymologie et sens (texte) | Wikipédia (articles de prénoms) | à évaluer |

## Limites connues
- Le Wiktionnaire contient des erreurs : l'article « Léa » le dit « pendant masculin » de Léo alors que Léa est un prénom féminin. Une seule source ne suffit donc pas pour une affirmation affichée à l'écran.
- Wikipédia reprend souvent les mêmes ouvrages que le Wiktionnaire : deux sources du même projet ne comptent pas comme deux sources indépendantes.

## Wikidata : ce qu'on a constaté (5 prénoms)
- Un même libellé peut correspondre à plusieurs éléments (« Marie » : un féminin, un mixte) ; un élément peut couvrir plusieurs langues (Gabriel : 8 langues).
- Les liens « même nom que » (P460) sont des équivalents d'autres langues, pas des variantes d'écriture : ne jamais les utiliser pour additionner des chiffres INSEE.
- Ils mélangent diminutifs, formes dérivées et quelques liens douteux : toute utilisation à l'écran passe par une relecture.
- Yanis n'a pas été trouvé avec un libellé français.
