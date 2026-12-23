# historique.py - SAE 15 : récupérer les relevés PASSÉS des parkings de Montpellier
# Le portail open data garde l'historique. collecte.py ne voit que le présent :
# ici on remonte dans le temps, pour comparer les mois et boucher les trous.
#
# Utilisation :
#   python historique.py          -> parkings voitures (un relevé toutes les 5 min)
#   python historique.py velos    -> stations vélos, 4 semaines : une par saison
#                                    (un relevé par minute : une année entière serait trop longue)
#
# Pour garder un fichier raisonnable, on enregistre UNE ligne par parking et par heure :
# la moyenne, le minimum, le maximum et le nombre de relevés de cette heure.
#
# PIÈGE : l'API écrit "+00:00" (heure UTC) mais ce sont en fait les heures de Montpellier.
# Preuve : l'heure de 2 h manque le 29/03 et existe en double le 25/10 (changements d'heure).
# On garde donc l'heure telle qu'elle est écrite, sans la convertir.

import csv
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests

ADRESSE = "https://portail-api-data.montpellier.fr"
PARIS = ZoneInfo("Europe/Paris")
LIMITE = 10000        # l'API ne renvoie jamais plus de 10 000 valeurs d'un coup

MAINTENANT = datetime.now(PARIS).strftime("%Y-%m-%dT%H:%M:%S")

# Pour chaque type : le chemin dans l'API, la mesure, les périodes, d'où viennent les id, où on écrit
REGLAGES = {
    "voitures": ("parking_timeseries", "availableSpotNumber",
                 [("2025-12-01T00:00:00", MAINTENANT)],
                 "donnees/voitures.csv", "donnees/historique_voitures.csv"),
    "velos": ("bikestation_timeseries", "availableBikeNumber",
              [("2026-01-19T00:00:00", "2026-01-26T00:00:00"),    # hiver
               ("2026-03-16T00:00:00", "2026-03-23T00:00:00"),    # printemps
               ("2026-06-15T00:00:00", "2026-06-22T00:00:00"),    # été
               ("2026-11-16T00:00:00", "2026-11-23T00:00:00")],   # automne
              "donnees/velos.csv", "donnees/historique_velos.csv"),
}


def en_date(texte):
    """Transforme "2026-11-01T00:05:10.000+00:00" en date Python (on ignore le faux "+00:00")."""
    return datetime.fromisoformat(texte[:19])


def demander(chemin, identifiant, mesure, debut, fin):
    """Une requête à l'API. Renvoie (dates, valeurs)."""
    url = f"{ADRESSE}/{chemin}/{identifiant}/attrs/{mesure}"
    for essai in range(4):
        try:
            reponse = requests.get(url, params={"fromDate": debut, "toDate": fin}, timeout=60)
            if reponse.status_code == 404:
                return [], []                      # pas de données pour cette période
            reponse.raise_for_status()
            contenu = reponse.json()
            return contenu["index"], contenu["values"]
        except (requests.RequestException, ValueError, KeyError) as erreur:
            print("   essai", essai + 1, "raté :", repr(erreur)[:120])
            time.sleep(5)
    raise SystemExit("L'API ne répond pas, relancer plus tard.")


def lire_tout(chemin, identifiant, mesure, debut, fin):
    """Lit toute la période, par paquets de 10 000 valeurs, et range les valeurs par heure :
    {"2026-11-01 14:00": [256, 258, ...], ...}"""
    heures = {}
    while debut < fin:
        dates, valeurs = demander(chemin, identifiant, mesure, debut, fin)
        for texte, valeur in zip(dates, valeurs):
            if valeur is not None:
                heure = en_date(texte).strftime("%Y-%m-%d %H:00")
                heures.setdefault(heure, []).append(valeur)
        if len(dates) < LIMITE:
            break                                  # paquet pas plein : on est arrivé au bout
        # paquet plein : la suite commence juste après la dernière date reçue
        debut = (en_date(dates[-1]) + timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%S")
        time.sleep(0.2)                            # on laisse respirer le serveur
    return heures


def telecharger(type_donnees):
    chemin, mesure, periodes, fichier_ids, fichier_sortie = REGLAGES[type_donnees]
    with open(fichier_ids, encoding="utf-8") as f:
        ids = sorted({l["id"] for l in csv.DictReader(f, delimiter=";")})

    with open(fichier_sortie, "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f, delimiter=";")
        ecrivain.writerow(["id", "heure", "moyenne", "min", "max", "nb_releves"])
        for n, identifiant in enumerate(ids, start=1):
            heures = {}
            for debut, fin in periodes:
                heures.update(lire_tout(chemin, identifiant, mesure, debut, fin))
            for heure in sorted(heures):
                v = heures[heure]
                ecrivain.writerow([identifiant, heure, round(sum(v) / len(v), 1),
                                   min(v), max(v), len(v)])
            print(f"[{n}/{len(ids)}] {identifiant} : {len(heures)} heures")
    print("Terminé :", fichier_sortie)


if __name__ == "__main__":
    telecharger("velos" if "velos" in sys.argv[1:] else "voitures")
