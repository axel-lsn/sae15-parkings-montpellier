# analyse.py - SAE 15 : analyser les relevés des parkings de Montpellier
# Lit donnees/voitures.csv et produit :
#   - des graphiques dans le dossier graphiques/
#   - un tableau de résultats : resultats/bilan_voitures.csv
#
# Taux d'occupation = part des places prises :
#   taux = (places_totales - places_libres) / places_totales * 100

import csv
import os
from datetime import datetime, timedelta
import matplotlib
matplotlib.use("Agg")          # pour enregistrer les images sans ouvrir de fenêtre
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

FICHIER_VOITURES = "donnees/voitures.csv"
DOSSIER_GRAPHIQUES = "graphiques"
DOSSIER_RESULTATS = "resultats"

BLEU = "#2a66a8"
ORANGE = "#d0582c"

SEUIL_SATURATION = 90             # à partir de 90 % on considère le parking saturé
TROU_MAX = timedelta(minutes=40)  # au-delà, on ne relie pas deux points de la courbe
SAUT_MAX = 30                     # +30 points d'un relevé au suivant (15 min) : impossible en vrai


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
    # Attention : on garde les relevés "Full" (complet), ce sont ceux qui montrent la saturation
    if ligne["statut"] == "Closed" or total <= 0:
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


def ranger_par_parking(lignes):
    """Range les relevés dans un dictionnaire : {nom du parking: [(date, taux), (date, taux), ...]}"""
    parkings = {}
    for l in lignes:
        t = taux_occupation(l)
        if t is not None:
            date = datetime.strptime(l["date"], "%Y-%m-%d %H:%M:%S")
            parkings.setdefault(l["nom"], []).append((date, t))
    return parkings


def enlever_capteurs_figes(parkings):
    """Enlève les parkings dont le taux n'a JAMAIS changé : le capteur ne marche pas."""
    bons = {}
    for nom, serie in parkings.items():
        valeurs_differentes = set(t for date, t in serie)
        if len(valeurs_differentes) > 1:
            bons[nom] = serie
        else:
            print(f"Capteur figé, parking écarté : {nom} (toujours {serie[0][1]:.1f} %)")
    return bons


def enlever_jours_aberrants(parkings):
    """Enlève les journées où le taux fait un saut impossible entre deux relevés qui se suivent.
    Un grand parking ne se remplit pas en 15 minutes : c'est le compteur qui a été recalé.
    On ne sait pas si c'est la valeur d'avant ou d'après qui est bonne, donc on écarte la journée."""
    propres = {}
    for nom, serie in parkings.items():
        jours_faux = set()
        for (date1, t1), (date2, t2) in zip(serie, serie[1:]):
            if date2 - date1 <= TROU_MAX and abs(t2 - t1) > SAUT_MAX:
                jours_faux.add(date2.date())
                print(f"Saut impossible : {nom} le {date2:%d/%m à %H:%M} "
                      f"({t1:.0f} % -> {t2:.0f} %), journée écartée")
        propres[nom] = [(date, t) for date, t in serie if date.date() not in jours_faux]
    return propres


def profil_horaire(serie):
    """Taux moyen pour chaque heure de la journée : {0: ..., 1: ..., ..., 23: ...}"""
    par_heure = {}
    for date, t in serie:
        par_heure.setdefault(date.hour, []).append(t)
    return {h: moyenne(par_heure[h]) for h in sorted(par_heure)}


def bilan(parkings):
    """Calcule les résultats de chaque parking, triés du plus rempli au moins rempli.

    Pour la moyenne : il manque des relevés à certaines heures. Si on faisait la moyenne de tout,
    les heures les mieux relevées compteraient plus que les autres. On calcule donc d'abord
    la moyenne de chaque heure, puis la moyenne de ces heures : chaque heure compte pareil."""
    resultats = []
    for nom, serie in parkings.items():
        taux = [t for date, t in serie]
        date_max, taux_max = max(serie, key=lambda point: point[1])
        satures = [t for t in taux if t >= SEUIL_SATURATION]
        resultats.append({
            "nom": nom,
            "moyenne": round(moyenne(list(profil_horaire(serie).values())), 1),
            "ecart_type": round(ecart_type(taux), 1),
            "min": round(min(taux), 1),
            "max": round(taux_max, 1),
            "date_du_max": date_max.strftime("%d/%m %H:%M"),
            "part_releves_satures": round(100 * len(satures) / len(taux), 1),
            "nb_releves": len(taux),
        })
    return sorted(resultats, key=lambda r: r["moyenne"], reverse=True)


def ecrire_bilan(resultats):
    """Enregistre le tableau de résultats dans un CSV."""
    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(f"{DOSSIER_RESULTATS}/bilan_voitures.csv", "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=resultats[0].keys(), delimiter=";")
        ecrivain.writeheader()
        ecrivain.writerows(resultats)


def periode(parkings):
    """Renvoie le texte "du 21/12 au 23/12/2026" pour les titres."""
    dates = [date for serie in parkings.values() for date, t in serie]
    return f"du {min(dates):%d/%m} au {max(dates):%d/%m/%Y}"


def enregistrer(nom):
    os.makedirs(DOSSIER_GRAPHIQUES, exist_ok=True)
    plt.savefig(f"{DOSSIER_GRAPHIQUES}/{nom}.png", dpi=130)
    plt.close()


def graphique_classement(resultats, titre_periode):
    """Pour chaque parking : un point = la moyenne, une barre fine = du minimum au maximum."""
    plt.figure(figsize=(9, 8))
    for y, r in enumerate(reversed(resultats)):
        plt.plot([r["min"], r["max"]], [y, y], color="#b7cbe0", linewidth=6, solid_capstyle="round")
        plt.plot(r["moyenne"], y, "o", color=BLEU, markersize=9)
    plt.yticks(range(len(resultats)), [r["nom"] for r in reversed(resultats)])
    plt.axvline(SEUIL_SATURATION, color=ORANGE, linestyle="--", linewidth=1.5)
    plt.text(SEUIL_SATURATION - 1, -0.9, "saturé", color="#444444", ha="right", va="center")
    plt.xlim(0, 100)
    plt.ylim(-1.4, len(resultats) - 0.4)
    plt.xlabel("Taux d'occupation (%)  -  point : moyenne, barre : du minimum au maximum")
    plt.title(f"Occupation des parkings voitures {titre_periode}")
    plt.grid(axis="x", color="#e6e6e6")
    plt.gca().set_axisbelow(True)
    plt.tight_layout()
    enregistrer("classement_parkings")


def graphique_evolution(parkings, resultats, titre_periode):
    """Une petite courbe par parking, toutes à la même échelle, pour comparer leurs formes."""
    colonnes = 4
    rangees = (len(resultats) + colonnes - 1) // colonnes
    fig, cases = plt.subplots(rangees, colonnes, figsize=(14, 2.5 * rangees),
                              sharex=True, sharey=True)
    cases = cases.flatten()
    for case, r in zip(cases, resultats):
        dates, taux = [], []
        for date, t in parkings[r["nom"]]:
            if dates and date - dates[-1] > TROU_MAX:
                dates.append(date)
                taux.append(float("nan"))      # trou dans les relevés : on coupe la courbe
            dates.append(date)
            taux.append(t)
        case.plot(dates, taux, color=BLEU, linewidth=1.8)
        case.axhline(SEUIL_SATURATION, color=ORANGE, linestyle="--", linewidth=1)
        case.set_title(r["nom"], fontsize=11)
        case.set_ylim(0, 100)
        case.grid(color="#eeeeee")
        case.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
        case.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m\n%Hh"))
        case.tick_params(labelsize=8)
    for case in cases[len(resultats):]:
        case.axis("off")                       # cases vides à la fin
    fig.suptitle(f"Taux d'occupation (%) de chaque parking {titre_periode}\n"
                 f"(courbe coupée = pas de relevé, pointillés = {SEUIL_SATURATION} %)", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    enregistrer("evolution_parkings")


def graphique_heures(parkings, resultats, titre_periode):
    """Tableau de couleurs : une ligne par parking, une colonne par heure. Foncé = plein."""
    tableau = []
    for r in resultats:
        profil = profil_horaire(parkings[r["nom"]])
        tableau.append([profil.get(h, float("nan")) for h in range(24)])
    plt.figure(figsize=(12, 8))
    plt.imshow(tableau, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    plt.colorbar(label="Taux d'occupation moyen (%)")
    for y, ligne in enumerate(tableau):
        for h, t in enumerate(ligne):
            if t == t:                         # faux si t est "nan" (pas de relevé à cette heure)
                plt.text(h, y, f"{t:.0f}", ha="center", va="center", fontsize=8,
                         color="white" if t > 60 else "#333333")
    plt.xticks(range(24), [f"{h}h" for h in range(24)], fontsize=9)
    plt.yticks(range(len(resultats)), [r["nom"] for r in resultats])
    plt.title(f"À quelle heure chaque parking est-il plein ? Taux moyen (%) {titre_periode}")
    plt.tight_layout()
    enregistrer("occupation_par_heure")


if __name__ == "__main__":
    lignes = lire_csv(FICHIER_VOITURES)
    parkings = enlever_capteurs_figes(ranger_par_parking(lignes))
    parkings = enlever_jours_aberrants(parkings)
    resultats = bilan(parkings)
    ecrire_bilan(resultats)

    texte = periode(parkings)
    graphique_classement(resultats, texte)
    graphique_evolution(parkings, resultats, texte)
    graphique_heures(parkings, resultats, texte)

    print(f"\nParkings voitures {texte}")
    for r in resultats:
        print(f"{r['nom']:25} moyenne {r['moyenne']:5} %   max {r['max']:5} % le {r['date_du_max']}"
              f"   saturé {r['part_releves_satures']} % des relevés")
    moyennes = [r["moyenne"] for r in resultats]
    print(f"\nEnsemble : moyenne {moyenne(moyennes):.1f} %, écart type entre parkings {ecart_type(moyennes):.1f} %")
