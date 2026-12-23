# historique.py - SAE 15 : récupérer les relevés PASSÉS des parkings de Montpellier
# Le portail open data garde l'historique (un relevé toutes les 5 min). collecte.py ne voit que
# le présent : ici on remonte dans le temps, pour comparer les mois et boucher les trous.
#
# Utilisation :
#   python historique.py          -> parkings voitures
#   python historique.py velos    -> stations vélos
#
# Pour garder un fichier raisonnable, on enregistre UNE ligne par parking et par heure.
# On peut arrêter (Ctrl+C) et relancer : les mois déjà récupérés ne sont pas redemandés.
# Pour ajouter les derniers jours plus tard : supprimer le fichier historique et relancer.

import csv
import os
import sys
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo
import requests

ADRESSE = "https://portail-api-data.montpellier.fr"
DEBUT = date(2025, 12, 1)            # un peu plus d'un an, pour avoir chaque mois
PARIS = ZoneInfo("Europe/Paris")

# Pour chaque type : le chemin dans l'API, la mesure demandée, d'où viennent les id, où on écrit
REGLAGES = {
    "voitures": ("parking_timeseries", "availableSpotNumber",
                 "donnees/voitures.csv", "donnees/historique_voitures.csv"),
    "velos": ("bikestation_timeseries", "availableBikeNumber",
              "donnees/velos.csv", "donnees/historique_velos.csv"),
}


def liste_mois(debut, fin):
    """Découpe la période en mois : [(1er décembre, 1er janvier), (1er janvier, 1er février), ...]"""
    mois = []
    while debut <= fin:
        if debut.month == 12:
            suivant = date(debut.year + 1, 1, 1)
        else:
            suivant = date(debut.year, debut.month + 1, 1)
        mois.append((debut, suivant))
        debut = suivant
    return mois


def lire_mois(chemin, identifiant, mesure, debut, fin):
    """Demande un mois de relevés. Renvoie une liste de (date, valeur), ou None si échec."""
    url = f"{ADRESSE}/{chemin}/{identifiant}/attrs/{mesure}"
    periode = {"fromDate": f"{debut}T00:00:00", "toDate": f"{fin}T00:00:00"}
    for essai in range(3):
        try:
            reponse = requests.get(url, params=periode, timeout=60)
            if reponse.status_code == 404:
                return []                                # pas de données pour ce mois
            reponse.raise_for_status()
            contenu = reponse.json()
            return list(zip(contenu["index"], contenu["values"]))
        except (requests.RequestException, ValueError, KeyError) as erreur:
            print("   essai", essai + 1, "raté :", repr(erreur)[:120])
            time.sleep(5)
    return None


def regrouper_par_heure(releves):
    """Range les relevés par heure (heure de Montpellier, l'API donne l'heure UTC)."""
    heures = {}
    for texte, valeur in releves:
        if valeur is None:
            continue
        moment = datetime.fromisoformat(texte.replace("Z", "+00:00")).astimezone(PARIS)
        heures.setdefault(moment.strftime("%Y-%m-%d %H:00"), []).append(valeur)
    return heures


def deja_faits(fichier):
    """Renvoie les (id, mois demandé) déjà présents dans le fichier."""
    if not os.path.exists(fichier):
        return set()
    with open(fichier, encoding="utf-8") as f:
        return {(l["id"], l["mois_demande"]) for l in csv.DictReader(f, delimiter=";")}


def telecharger(type_donnees):
    chemin, mesure, fichier_ids, fichier_sortie = REGLAGES[type_donnees]
    with open(fichier_ids, encoding="utf-8") as f:
        ids = sorted({l["id"] for l in csv.DictReader(f, delimiter=";")})
    aujourdhui = datetime.now(PARIS).date()
    mois = liste_mois(DEBUT, aujourdhui)
    faits = deja_faits(fichier_sortie)
    rates = 0

    nouveau = not os.path.exists(fichier_sortie)
    with open(fichier_sortie, "a", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f, delimiter=";")
        if nouveau:
            ecrivain.writerow(["mois_demande", "id", "heure", "moyenne", "min", "max", "nb_releves"])
        for n, identifiant in enumerate(ids, start=1):
            print(f"[{n}/{len(ids)}] {identifiant}")
            for debut, fin in mois:
                if (identifiant, str(debut)) in faits:
                    continue
                releves = lire_mois(chemin, identifiant, mesure, debut, fin)
                if releves is None:
                    rates += 1
                    continue
                for heure, v in sorted(regrouper_par_heure(releves).items()):
                    ecrivain.writerow([debut, identifiant, heure, round(sum(v) / len(v), 1),
                                       min(v), max(v), len(v)])
                f.flush()                                # on écrit tout de suite sur le disque
                print(f"   {debut:%m/%Y} : {len(releves)} relevés")
                time.sleep(0.3)                          # on laisse respirer le serveur
    print("Terminé :", fichier_sortie, "-", rates, "mois ratés (relancer le programme s'il y en a)")


if __name__ == "__main__":
    telecharger("velos" if "velos" in sys.argv[1:] else "voitures")
