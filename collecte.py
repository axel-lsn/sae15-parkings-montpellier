# collecte.py - SAE 15 : relever l'occupation des parkings de Montpellier
# Enregistre les places libres des parkings VOITURES et des stations VELOMAGG
# dans deux fichiers CSV (une ligne par parking et par relevé).
#
# Utilisation :
#   python collecte.py        -> un seul relevé (utilisé par GitHub Actions)
#   python collecte.py boucle -> un relevé toutes les TE secondes pendant DUREE

import requests
import time
import csv
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

# Nouvelle adresse depuis juin 2026 (l'ancienne, montpellier3m.fr, ne répond plus)
URL_VOITURES = "https://portail-api-data.montpellier.fr/offstreetparking?limit=1000"
URL_VELOS = "https://portail-api-data.montpellier.fr/bikestation?limit=1000"

FICHIER_VOITURES = "donnees/voitures.csv"
FICHIER_VELOS = "donnees/velos.csv"

TE = 900               # période d'échantillonnage : 900 s = 15 min
DUREE = 14 * 24 * 3600 # durée de la collecte en mode boucle : 14 jours


def valeur(objet, cle):
    """Renvoie objet[cle]["value"], ou None si le champ n'existe pas.
    Dans le JSON de Montpellier, chaque info est rangée comme ça :
    "totalSpotNumber": {"type": "Property", "value": 431}"""
    champ = objet.get(cle)
    if isinstance(champ, dict):
        return champ.get("value")
    return None


def coordonnees(objet):
    """Renvoie (latitude, longitude). Attention : le JSON donne [longitude, latitude]."""
    loc = valeur(objet, "location")
    try:
        lon, lat = loc["coordinates"]
        return lat, lon
    except (TypeError, KeyError, ValueError):
        return None, None


def lire_api(url):
    """Envoie la requête HTTP et renvoie la liste des parkings (liste vide si erreur)."""
    try:
        reponse = requests.get(url, timeout=30)
        reponse.raise_for_status()
        return reponse.json()
    except Exception as erreur:
        # On garde une trace de l'erreur dans un fichier pour pouvoir la lire plus tard
        message = datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d %H:%M:%S")
        message += " | " + url + " | " + repr(erreur)[:300]
        print(message)
        os.makedirs("donnees", exist_ok=True)
        with open("donnees/erreurs.txt", "a", encoding="utf-8") as f:
            f.write(message + "\n")
        return []


def ajouter_lignes(fichier, entete, lignes):
    """Ajoute des lignes à la fin d'un CSV. Écrit l'en-tête si le fichier est nouveau."""
    os.makedirs(os.path.dirname(fichier), exist_ok=True)
    nouveau = not os.path.exists(fichier)
    with open(fichier, "a", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f, delimiter=";")
        if nouveau:
            ecrivain.writerow(entete)
        ecrivain.writerows(lignes)


def releve():
    """Fait UN relevé complet : voitures + vélos."""
    # Heure de Montpellier (pas l'heure UTC du serveur)
    heure = datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d %H:%M:%S")

    # 1) Parkings voitures
    lignes = []
    for p in lire_api(URL_VOITURES):
        lat, lon = coordonnees(p)
        lignes.append([heure, p.get("id"), valeur(p, "name"), valeur(p, "status"),
                       valeur(p, "availableSpotNumber"), valeur(p, "totalSpotNumber"),
                       lat, lon])
    ajouter_lignes(FICHIER_VOITURES,
                   ["date", "id", "nom", "statut", "places_libres", "places_totales", "lat", "lon"],
                   lignes)

    # 2) Stations vélos (Vélomagg)
    lignes_velo = []
    for s in lire_api(URL_VELOS):
        lat, lon = coordonnees(s)
        adresse = valeur(s, "address")
        nom = adresse.get("streetAddress") if isinstance(adresse, dict) else adresse
        lignes_velo.append([heure, s.get("id"), nom, valeur(s, "status"),
                            valeur(s, "availableBikeNumber"), valeur(s, "freeSlotNumber"),
                            valeur(s, "totalSlotNumber"), lat, lon])
    ajouter_lignes(FICHIER_VELOS,
                   ["date", "id", "nom", "statut", "velos_dispo", "bornes_libres", "bornes_totales", "lat", "lon"],
                   lignes_velo)

    print(heure, ":", len(lignes), "parkings voiture,", len(lignes_velo), "stations vélo")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "boucle":
        debut = time.time()
        while time.time() - debut < DUREE:
            releve()
            time.sleep(TE)
    else:
        releve()
