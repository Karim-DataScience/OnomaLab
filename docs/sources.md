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

## Wikidata : graphies (exports de 5 à 9 prénoms)
- Libellés hébreu (he) et arabe (ar) présents pour plusieurs prénoms ; persan (fa) rare (1 sur 5) ; **aucun libellé en tifinagh**.
- Les libellés `kab` (kabyle) et `tr` (turc) sont des copies du libellé français : ils ne sont pas des graphies.
- Un libellé hébreu ou arabe peut être une translittération de la prononciation française (Marie : מארי) et non la forme d'origine (Miryam : מרים). Candidats à relire, jamais des faits.
- Conclusion : Wikidata ne fournit pas les graphies du pack amazigh ; pour les packs hébreu et perse, il ne sert que de piste.

## Couverture du Wiktionnaire français
- Environ 9 400 prénoms français (5 197 féminins, 3 754 masculins, 469 mixtes) d'après la catégorie « Prénoms en français ».
- Très peu de prénoms dans les catégories turc, amazigh (chaoui) ou arabe : ces packs ne peuvent pas reposer sur le Wiktionnaire français.

## Sélection : constats sur les 9 456 titres du Wiktionnaire
- 7 042 titres ont des naissances dans l'INSEE ; 2 414 n'en ont aucune (prénoms rares ou étrangers).
- Le Wiktionnaire contient des doublons de graphie (André / Andre, Louis / Louïs, Eric / Éric, Catherine / Cathérine) : sans regroupement, ils occupent plusieurs places du classement et comptent deux fois les mêmes naissances.
- Classés sur 1900-2025, les prénoms de tête sont anciens (Marie, Pierre, Michel). Pour des vidéos destinées à de futurs parents, classer sur les naissances récentes (`--depuis 2000`).
- Des prénoms très donnés n'ont aucun titre dans les catégories listées (JEAN, JOHAN, LUNA, AMIRA, ANIS…) : certains sont dans des sous-catégories d'origine, d'autres n'ont peut-être pas de page prénom.
