# analyse.py - SAE 15 : analyser les relevés des parkings de Montpellier
# Lit donnees/voitures.csv et produit des graphiques dans le dossier graphiques/
#
# Taux d'occupation = part des places prises :
#   taux = (places_totales - places_libres) / places_totales * 100

import csv
import os
import matplotlib
matplotlib.use("Agg")          # pour enregistrer les images sans ouvrir de fenêtre
import matplotlib.pyplot as plt

FICHIER_VOITURES = "donnees/voitures.csv"
DOSSIER_GRAPHIQUES = "graphiques"


def lire_csv(fichier):
    """Lit un CSV (séparateur ;) et renvoie une liste de dictionnaires,
    un par ligne. Ex : {"date": "...", "nom": "Corum", "places_libres": "120", ...}"""
    with open(fichier, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def taux_occupation(ligne):
    """Renvoie le taux d'occupation (en %) d'un relevé, ou None si le relevé est inutilisable
    (parking fermé, valeur manquante, valeur aberrante)."""
    try:
        libres = int(ligne["places_libres"])
        total = int(ligne["places_totales"])
    except (ValueError, TypeError):
        return None                      # valeur vide ou pas un nombre
    if ligne["statut"] != "Open" or total <= 0:
        return None                      # parking fermé ou capacité impossible
    if libres < 0 or libres > total:
        return None                      # donnée aberrante : on l'écarte
    return (total - libres) / total * 100


def moyenne(valeurs):
    """Moyenne : somme des valeurs divisée par leur nombre (formule du cours)."""
    return sum(valeurs) / len(valeurs)


def ecart_type(valeurs):
    """Écart type : racine de la moyenne des carrés des écarts à la moyenne (formule du cours)."""
    m = moyenne(valeurs)
    return (sum((x - m) ** 2 for x in valeurs) / len(valeurs)) ** 0.5


def graphique_dernier_releve(lignes):
    """Diagramme en barres : taux d'occupation de chaque parking au dernier relevé."""
    derniere_date = max(l["date"] for l in lignes)
    noms, taux = [], []
    for l in lignes:
        t = taux_occupation(l)
        if l["date"] == derniere_date and t is not None:
            noms.append(l["nom"])
            taux.append(t)

    # On trie du plus rempli au moins rempli pour que ce soit lisible
    paires = sorted(zip(taux, noms))
    taux = [p[0] for p in paires]
    noms = [p[1] for p in paires]

    plt.figure(figsize=(9, 7))
    plt.barh(noms, taux, color="#3b6ea5")
    plt.axvline(moyenne(taux), color="#d0582c", linestyle="--",
                label=f"Moyenne : {moyenne(taux):.1f} %")
    plt.xlim(0, 100)
    plt.xlabel("Taux d'occupation (%)")
    plt.title(f"Occupation des parkings voitures - relevé du {derniere_date}")
    plt.legend()
    plt.tight_layout()
    os.makedirs(DOSSIER_GRAPHIQUES, exist_ok=True)
    plt.savefig(f"{DOSSIER_GRAPHIQUES}/occupation_dernier_releve.png", dpi=120)
    plt.close()

    print(f"Relevé du {derniere_date} : {len(taux)} parkings")
    print(f"Moyenne : {moyenne(taux):.1f} %   Écart type : {ecart_type(taux):.1f} %")
    print(f"Le plus rempli : {noms[-1]} ({taux[-1]:.1f} %)")
    print(f"Le moins rempli : {noms[0]} ({taux[0]:.1f} %)")


if __name__ == "__main__":
    lignes = lire_csv(FICHIER_VOITURES)
    graphique_dernier_releve(lignes)
