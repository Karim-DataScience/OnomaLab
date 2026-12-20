# Licences des données

Une ligne par source utilisée. **Rien n'est indexé tant que la licence n'est pas vérifiée et notée ici.**

| Source | Pack(s) | Licence | Usage autorisé | Attribution requise | Vérifié le |
|---|---|---|---|---|---|
| INSEE, Fichier des prénoms (état civil, 1900-2025) | tous | à vérifier (Licence Ouverte / Etalab 2.0 probable, non confirmée) | statistiques de popularité | à vérifier (citer l'INSEE et l'édition) | |
| Wiktionnaire (dump) | francais, autres | CC BY-SA (à confirmer) | à vérifier | oui, partage à l'identique | |
| Gallica / Archive.org (ouvrages du domaine public) | francais, hebreu, perse | domaine public (à confirmer œuvre par œuvre) | à vérifier | | |
| Ouvrages universitaires récents (amazigh, etc.) | amazigh | droit d'auteur (à confirmer) | à vérifier | | |

## Notes INSEE

- Page de téléchargement : insee.fr, « Fichier des prénoms État civil » (fichier national, CSV ou Parquet).
- Effectifs arrondis au multiple de 5 : `total_naissances` est un ordre de grandeur, à annoncer comme tel.
- Les prénoms rares sont regroupés (`_PRENOMS_RARES`) et certains prénoms n'ont pas d'année (`XXXX`) : ils sont écartés.
- Les accents sont absents du fichier : la comparaison se fait sur la forme normalisée.
- L'INSEE précise ne pas garantir l'absence d'omissions ou d'erreurs ; l'exhaustivité n'est pas garantie avant 1946.
