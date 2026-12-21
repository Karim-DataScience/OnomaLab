# Licences des données

Une ligne par source utilisée. **Rien n'est indexé tant que la licence n'est pas vérifiée et notée ici.**

| Source | Pack(s) | Licence | Usage autorisé | Attribution requise | Vérifié le |
|---|---|---|---|---|---|
| INSEE, Fichier des prénoms (état civil, 1900-2025) | tous | Licence Ouverte 2.0 (Etalab), selon un texte fourni par Karim ; à confirmer sur la page INSEE | statistiques de popularité, y compris commercial | oui : citer l'INSEE, le Fichier des prénoms et la date de mise à jour (16/07/2026 sur la page consultée) | à compléter |
| Wiktionnaire (dump frwiktionary) | francais, autres | CC BY-SA 4.0 non transposée (page Wiktionnaire:Copyright) | copie et modification autorisées, y compris commercial, aux mêmes conditions | oui : attribution et partage dans les mêmes conditions | 2026-12-21 (page Copyright lue ; conséquences pour les fiches à trancher, voir docs/legal.md) |
| Wikidata (requêtes SPARQL) | tous | CC0 (à confirmer sur la page de licence de Wikidata) | équivalences de prénoms, graphies, genre | non requise | |
| Gallica / Archive.org (ouvrages du domaine public) | francais, hebreu, perse | domaine public (à confirmer œuvre par œuvre) | à vérifier | | |
| Ouvrages universitaires récents (amazigh, etc.) | amazigh | droit d'auteur (à confirmer) | à vérifier | | |

## Notes INSEE

- Page de téléchargement : insee.fr, « Fichier des prénoms État civil » (fichier national, CSV ou Parquet).
- Effectifs arrondis au multiple de 5 : `total_naissances` est un ordre de grandeur, à annoncer comme tel.
- Les prénoms rares sont regroupés (`_PRENOMS_RARES`) et certains prénoms n'ont pas d'année (`XXXX`) : ils sont écartés.
- Les accents sont absents du fichier : la comparaison se fait sur la forme normalisée.
- L'INSEE précise ne pas garantir l'absence d'omissions ou d'erreurs ; l'exhaustivité n'est pas garantie avant 1946.
- Édition 2026 (publiée le 16/07/2026) : colonnes `sexe`, `prenom`, `periode` (année), `valeur` (effectif arrondi au multiple de 5), `rang`.
- Le fichier national est fourni en archive `prenoms-2025-nat_csv.zip` : le décompresser dans `data/raw/`.
- Licence : la page de téléchargement ne l'indique pas ; la Licence Ouverte 2.0 a été indiquée par un texte collé sans source primaire. Confirmer dans les mentions légales de l'INSEE ou la fiche `DS_PRENOM` du catalogue INSEE, puis remplir la date de vérification ci-dessus.

## Wiktionnaire

- Source `wiktionnaire-fr` dans `packs/francais/pack.yaml`, statut `a_verifier` : l'indexation est refusée tant que le statut n'est pas `verifie`.
- Pour passer à `verifie` : confirmer la licence (version de CC BY-SA, conditions d'attribution) sur la page du projet, puis remplir la ligne du tableau ci-dessus.
- La page de licence précise que des articles peuvent inclure du matériel extérieur sous d'autres droits (citations d'ouvrages, images) : les citations sont donc écartées des extraits.
- Chaque extrait garde sa provenance (titre de la page, année du dump) pour pouvoir être cité à l'écran.
