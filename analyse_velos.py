# analyse_velos.py - SAE 15 : les stations Vélomagg, et leur lien avec les parkings voitures
# Lit donnees/historique_velos.csv (4 semaines de 2026, une par saison) et donnees/velos.csv (robot)
#
# Question du maire : l'occupation des vélos est-elle liée à l'usage de la voiture ?
# Idée : si les gens se garent puis prennent un vélo, alors quand un parking se remplit,
# la station d'à côté se vide. La corrélation entre les deux serait nettement négative.

import csv
import math
import os
from datetime import datetime
import matplotlib.pyplot as plt
from analyse import (lire_csv, moyenne, ecart_type, enregistrer, BLEU, ORANGE,
                     DOSSIER_RESULTATS, FICHIER_VOITURES)
from analyse_annee import lire_historique, moyenne_par

FICHIER_VELOS = "donnees/velos.csv"
FICHIER_HISTORIQUE_VELOS = "donnees/historique_velos.csv"
SEMAINES = {1: "19-20 janv.", 3: "16-22 mars", 6: "15-21 juin", 11: "16-22 nov."}
DISTANCE_MAX = 300      # mètres : au-delà, on ne considère plus que la station est "à côté"


def correlation(x, y):
    """Coefficient de corrélation, entre -1 et 1 (formule du cours) :
    moyenne des produits des écarts à la moyenne, divisée par le produit des écarts types.
    Proche de 1 : varient ensemble. Proche de -1 : en sens inverse. Proche de 0 : pas de lien."""
    mx, my = moyenne(x), moyenne(y)
    covariance = moyenne([(a - mx) * (b - my) for a, b in zip(x, y)])
    return covariance / (ecart_type(x) * ecart_type(y))


def distance(a, b):
    """Distance en mètres entre deux lieux (1 degré de latitude = 111 320 m)."""
    dy = (float(a["lat"]) - float(b["lat"])) * 111320
    dx = (float(a["lon"]) - float(b["lon"])) * 111320 * math.cos(math.radians(43.6))
    return math.hypot(dx, dy)


def lire_velos():
    """Renvoie {id de la station: {date: nombre moyen de vélos}}"""
    stations = {}
    for l in lire_csv(FICHIER_HISTORIQUE_VELOS):
        date = datetime.strptime(l["heure"], "%Y-%m-%d %H:%M")
        stations.setdefault(l["id"], {})[date] = float(l["moyenne"])
    return stations


def velos_dans_la_ville(stations):
    """Nombre total de vélos posés dans les stations, heure par heure : {date: total}"""
    total = {}
    for serie in stations.values():
        for date, v in serie.items():
            total[date] = total.get(date, 0) + v
    return total


def total_decembre():
    """Même chose pour décembre, avec les relevés du robot : moyenne du total de chaque relevé."""
    total = {}
    for l in lire_csv(FICHIER_VELOS):
        total[l["date"]] = total.get(l["date"], 0) + int(l["velos_dispo"])
    return moyenne(list(total.values()))


def graphique_total(total, bornes):
    noms = list(SEMAINES.values()) + ["depuis le 21 déc."]
    valeurs = [moyenne([v for d, v in total.items() if d.month == m]) for m in SEMAINES]
    valeurs.append(total_decembre())
    plt.figure(figsize=(8, 5))
    plt.bar(noms, valeurs, color=BLEU, width=0.6)
    for x, v in enumerate(valeurs):
        plt.text(x, v + 6, f"{v:.0f}", ha="center")
    plt.ylim(0, max(valeurs) * 1.15)
    plt.ylabel("Vélos posés dans les stations (moyenne)")
    plt.title(f"De moins en moins de vélos Vélomagg en station en 2026\n(52 stations, {bornes} bornes)")
    plt.tight_layout()
    enregistrer("velos_total")
    return dict(zip(noms, [round(v) for v in valeurs]))


def graphique_journee(total, voitures):
    """Journée type en semaine : voitures en haut, vélos en bas (deux graphiques, deux échelles)."""
    fig, cases = plt.subplots(2, 3, figsize=(12, 6), sharex=True, sharey="row")
    for c, m in enumerate([3, 6, 11]):
        v = moyenne_par([(d, t) for d, t in voitures.items() if d in total and d.month == m and d.weekday() < 5],
                        lambda d: d.hour)
        b = moyenne_par([(d, t) for d, t in total.items() if d.month == m and d.weekday() < 5], lambda d: d.hour)
        cases[0][c].plot(list(v), list(v.values()), color=BLEU, linewidth=2)
        cases[1][c].plot(list(b), list(b.values()), color=ORANGE, linewidth=2)
        cases[0][c].set_title(SEMAINES[m])
        cases[0][c].set_ylim(0, 100)
        cases[1][c].set_ylim(0, 350)
        cases[1][c].set_xticks([0, 6, 12, 18, 23], ["0h", "6h", "12h", "18h", "23h"])
        for case in (cases[0][c], cases[1][c]):
            case.grid(color="#eeeeee")
    cases[0][0].set_ylabel("Occupation des\nparkings voitures (%)")
    cases[1][0].set_ylabel("Vélos posés\ndans les stations")
    fig.suptitle("Du lundi au vendredi, les parkings se remplissent mais les stations vélo bougent à peine")
    fig.tight_layout()
    enregistrer("velos_journee_type")


def liens_par_parking(parkings, stations):
    """Pour chaque parking ayant une station à moins de 300 m : corrélation voitures / vélos."""
    lieux_p = {l["nom"]: l for l in lire_csv(FICHIER_VOITURES)}
    lieux_v = {l["id"]: l for l in lire_csv(FICHIER_VELOS)}
    resultats = []
    for nom, serie in parkings.items():
        proche = min(stations, key=lambda s: distance(lieux_p[nom], lieux_v[s]))
        metres = distance(lieux_p[nom], lieux_v[proche])
        if metres > DISTANCE_MAX:
            continue
        ligne = {"parking": nom, "station": lieux_v[proche]["nom"], "distance_m": round(metres)}
        for m in [3, 6, 11]:
            points = [(t, stations[proche][d]) for d, t in serie if d.month == m and d in stations[proche]]
            x, y = [p[0] for p in points], [p[1] for p in points]
            fige = len(set(y)) < 3            # la station n'a presque pas bougé : calcul impossible
            ligne[SEMAINES[m]] = "" if fige or len(points) < 48 else round(correlation(x, y), 2)
        resultats.append(ligne)
    return resultats


def graphique_liens(liens):
    symboles = {3: ("o", BLEU), 6: ("s", ORANGE), 11: ("^", "#555555")}
    liens = sorted(liens, key=lambda l: l["parking"], reverse=True)
    plt.figure(figsize=(9, 6.5))
    plt.axvspan(-0.3, 0.3, color="#eeeeee")
    for m, (forme, couleur) in symboles.items():
        points = [(l[SEMAINES[m]], y) for y, l in enumerate(liens) if l[SEMAINES[m]] != ""]
        plt.plot([p[0] for p in points], [p[1] for p in points], forme, color=couleur,
                 markersize=9, label=SEMAINES[m])
    plt.yticks(range(len(liens)), [f"{l['parking']}  ({l['distance_m']} m)" for l in liens])
    plt.xlim(-1, 1)
    plt.grid(axis="y", color="#eeeeee")
    plt.xlabel("Corrélation entre le taux du parking et les vélos de la station la plus proche\n"
               "(zone grise : lien très faible ou nul)")
    plt.title("Quand le parking se remplit, la station vélo d'à côté se vide-t-elle ?")
    plt.legend(loc="lower left")
    plt.tight_layout()
    enregistrer("velos_correlation")


if __name__ == "__main__":
    parkings = lire_historique()
    stations = lire_velos()
    total = velos_dans_la_ville(stations)
    bornes = sum({l["id"]: int(l["bornes_totales"]) for l in lire_csv(FICHIER_VELOS)}.values())

    # Taux moyen de tous les parkings voitures, heure par heure
    par_date = {}
    for serie in parkings.values():
        for date, t in serie:
            par_date.setdefault(date, []).append(t)
    voitures = {d: moyenne(v) for d, v in par_date.items()}

    print("Vélos en station :", graphique_total(total, bornes), "pour", bornes, "bornes")
    graphique_journee(total, voitures)
    for m in [3, 6, 11]:
        dates = [d for d in total if d.month == m and d in voitures]
        r = correlation([voitures[d] for d in dates], [total[d] for d in dates])
        print(f"Toute la ville, {SEMAINES[m]} : corrélation = {r:.2f}")

    liens = liens_par_parking(parkings, stations)
    graphique_liens(liens)
    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(f"{DOSSIER_RESULTATS}/lien_voitures_velos.csv", "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=liens[0].keys(), delimiter=";")
        ecrivain.writeheader()
        ecrivain.writerows(liens)
    for l in liens:
        print(l)
