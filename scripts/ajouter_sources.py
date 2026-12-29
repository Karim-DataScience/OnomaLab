"""Ajoute wikipedia-en et yonge-1884 à pack.yaml sans toucher aux statuts existants."""

from pathlib import Path

chemin = Path("packs/francais/pack.yaml")
contenu = chemin.read_bytes().decode("utf-8")
ajout = ""
for identifiant, nom, genre, licence in (
    ("wikipedia-en", "Wikipedia en anglais", "web", "CC BY-SA 4.0"),
    ("yonge-1884", "Yonge, History of Christian Names (1884)", "livre", "domaine public"),
):
    if f"id: {identifiant}" not in contenu:
        ajout += (
            f"  - id: {identifiant}\n    nom: {nom}\n    type: {genre}\n"
            f'    statut: a_verifier\n    licence: "{licence}"\n'
        )
i = contenu.rindex("\nnotes:") + 1  # la clé de fin, pas celles des sources
chemin.write_bytes((contenu[:i] + ajout + contenu[i:]).encode("utf-8"))
print("sources ajoutées" if ajout else "rien à ajouter")
