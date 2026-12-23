# analyse_annee.py - SAE 15 : l'année 2026 des parkings voitures de Montpellier
# Lit donnees/historique_voitures.csv (créé par historique.py : une ligne par parking et par heure)
# Répond aux questions du maire : taux moyen, saturation, jours et mois chargés, règles d'évolution.

import csv
import os
from datetime import datetime
import matplotlib.pyplot as plt
from analyse import (lire_csv, moyenne, ecart_type, enregistrer, BLEU, ORANGE,
                     SEUIL_SATURATION, DOSSIER_RESULTATS, FICHIER_VOITURES)

FICHIER_HISTORIQUE = "donnees/historique_voitures.csv"
ANNEE = 2026        # décembre 2025 est écarté : compteurs mélangés (Corum, Europa) et valeurs fausses
JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
DERIVE_MAX = 10     # si le taux à 4 h du matin varie plus que ça (écart type), le compteur dérive
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def lire_historique():
    """Renvoie {nom du parking: [(date, taux), ...]} pour l'année étudiée, après nettoyage."""
    # L'historique ne donne que l'id et les places libres : nom et capacité viennent de voitures.csv
    noms, totaux = {}, {}
    for l in lire_csv(FICHIER_VOITURES):
        noms[l["id"]] = l["nom"]
        totaux[l["id"]] = int(l["places_totales"])

    parkings = {}
    ecartes, vides = 0, 0
    for l in lire_csv(FICHIER_HISTORIQUE):
        date = datetime.strptime(l["heure"], "%Y-%m-%d %H:%M")
        if date.year != ANNEE:
            continue
        total = totaux[l["id"]]
        # Plus de places libres que de places : impossible.
        if int(l["max"]) > 1.1 * total or int(l["min"]) < 0:
            ecartes += 1                 # gros écart : valeur aberrante, on l'écarte
            continue
        libres = float(l["moyenne"])
        if libres > total:
            vides += 1                   # petit écart (moins de 10 %) : compteur un peu décalé,
            libres = total               # le parking est vide -> 0 %
        parkings.setdefault(noms[l["id"]], []).append((date, (total - libres) / total * 100))
    print(f"{ecartes} heures aberrantes écartées, {vides} heures ramenées à 0 %")
    return parkings


def moyenne_par(serie, cle):
    """Regroupe les taux selon une clé (heure, jour, mois...) et fait la moyenne de chaque groupe.
    Ex : moyenne_par(serie, lambda d: d.month) -> {1: 45.2, 2: 47.0, ...}"""
    groupes = {}
    for date, t in serie:
        groupes.setdefault(cle(date), []).append(t)
    return {k: moyenne(groupes[k]) for k in sorted(groupes)}


def moyenne_equilibree(serie):
    """Moyenne où chaque heure de la journée compte pareil, même s'il manque des relevés."""
    return moyenne(list(moyenne_par(serie, lambda d: d.hour).values()))


def activite(serie):
    """Activité de chaque jour = taux à 14 h - taux à 4 h : {jour: activité}.

    Pourquoi ? Certains compteurs dérivent : ils ratent des sorties, le taux monte peu à peu,
    puis il retombe quand le compteur est remis à zéro. Le taux moyen est alors faussé.
    L'erreur est presque la même à 4 h et à 14 h : en faisant la différence, elle s'annule."""
    taux = {date: t for date, t in serie}
    resultat = {}
    for date in taux:
        if date.hour == 14 and date.replace(hour=4) in taux:
            resultat[date.date()] = taux[date] - taux[date.replace(hour=4)]
    return resultat


def tableau_activite(parkings, noms, cle, valeurs_cle, jours_gardes):
    """Une ligne par parking, une colonne par mois (ou par jour) : activité moyenne."""
    tableau = []
    for nom in noms:
        jours = activite(parkings[nom])
        ligne = []
        for v in valeurs_cle:
            valeurs = [a for jour, a in jours.items() if cle(jour) == v and jour.weekday() in jours_gardes]
            ligne.append(moyenne(valeurs) if len(valeurs) >= 5 else float("nan"))
        tableau.append(ligne)
    return tableau


def derive_nuit(serie):
    """Écart type du taux à 4 h du matin. Grand = le compteur dérive (la nuit devrait être stable)."""
    return ecart_type([t for date, t in serie if date.hour == 4])


def tableau_par(parkings, noms, cle, valeurs_cle):
    """Une ligne par parking, une colonne par jour (ou par mois) : taux moyen équilibré."""
    tableau = []
    for nom in noms:
        ligne = []
        for v in valeurs_cle:
            serie = [(d, t) for d, t in parkings[nom] if cle(d) == v]
            assez = len(serie) >= 5 * 24          # moins de 5 jours de relevés : pas fiable
            ligne.append(moyenne_equilibree(serie) if assez else float("nan"))
        tableau.append(ligne)
    return tableau


def bilan_annee(parkings):
    """Résultats de l'année pour chaque parking, du plus rempli au moins rempli."""
    resultats = []
    for nom, serie in parkings.items():
        taux = [t for d, t in serie]
        jours = {d.date() for d, t in serie}
        jours_satures = {d.date() for d, t in serie if t >= SEUIL_SATURATION}
        profil = moyenne_par(serie, lambda d: d.hour)
        par_mois = [moyenne_equilibree([(d, t) for d, t in serie if d.month == m])
                    for m in sorted({d.month for d, t in serie})]
        resultats.append({
            "nom": nom,
            "moyenne": round(moyenne(par_mois), 1),       # chaque mois compte pareil
            "ecart_type": round(ecart_type(taux), 1),
            "max": round(max(taux), 1),
            "heure_de_pointe": f"{max(profil, key=profil.get)}h",
            "taux_a_la_pointe": round(max(profil.values()), 1),
            "jours_satures": len(jours_satures),
            "jours_releves": len(jours),
            "part_jours_satures": round(100 * len(jours_satures) / len(jours), 1),
            "derive_nuit": round(derive_nuit(serie), 1),
            "compteur_fiable": "oui" if derive_nuit(serie) <= DERIVE_MAX else "non",
        })
    return sorted(resultats, key=lambda r: r["moyenne"], reverse=True)


def graphique_couleurs(tableau, noms, colonnes, titre, fichier, legende, maxi=100):
    """Tableau de couleurs : foncé = grand. La dernière ligne est la moyenne des parkings.
    Pour cette moyenne on ne prend que les parkings relevés dans TOUTES les colonnes : sinon
    l'arrivée d'un parking très plein en avril (Triangle, Pitot) ferait croire à une hausse."""
    complets = [ligne for ligne in tableau if all(t == t for t in ligne)]   # t == t : faux si "nan"
    ensemble = [moyenne([ligne[c] for ligne in complets]) for c in range(len(colonnes))]
    tableau = tableau + [ensemble]
    noms = noms + [f"MOYENNE ({len(complets)} parkings)"]
    plt.figure(figsize=(4 + 0.65 * len(colonnes), 8.5))
    plt.imshow(tableau, cmap="Blues", vmin=0, vmax=maxi, aspect="auto")
    plt.colorbar(label=legende)
    for y, ligne in enumerate(tableau):
        for x, t in enumerate(ligne):
            plt.text(x, y, f"{t:.0f}" if t == t else "-", ha="center", va="center", fontsize=9,
                     color="white" if t > 0.6 * maxi else "#333333")
    plt.axhline(len(tableau) - 1.5, color="white", linewidth=4)
    plt.xticks(range(len(colonnes)), colonnes)
    plt.yticks(range(len(noms)), noms)
    plt.title(titre)
    plt.tight_layout()
    enregistrer(fichier)
    return ensemble


def graphique_saturation(resultats):
    """Barres : part des jours où le parking a été saturé pendant au moins une heure."""
    tries = sorted(resultats, key=lambda r: r["part_jours_satures"])
    valeurs = [r["part_jours_satures"] for r in tries]
    plt.figure(figsize=(9, 7.5))
    etiquettes = [r["nom"] + ("" if r["compteur_fiable"] == "oui" else " *") for r in tries]
    plt.barh(etiquettes, valeurs, color=BLEU, height=0.7)
    for y, r in enumerate(tries):
        plt.text(valeurs[y] + 0.8, y, f"{r['jours_satures']} jours sur {r['jours_releves']}",
                 va="center", fontsize=9, color="#333333")
    plt.xlim(0, max(valeurs) * 1.25)
    plt.xlabel(f"Part des jours avec au moins une heure à {SEUIL_SATURATION} % ou plus (%)\n"
               "* compteur qui dérive : résultat à prendre avec prudence")
    plt.title(f"Quels parkings saturent ? (année {ANNEE})")
    plt.tight_layout()
    enregistrer("annee_saturation")


def graphique_derive(parkings):
    """Montre la dérive : taux à 4 h du matin, chaque jour, pour un bon et deux mauvais compteurs."""
    exemples = ["Euromédecine", "Occitanie", "Comédie"]
    fig, cases = plt.subplots(3, 1, figsize=(11, 7), sharex=True, sharey=True)
    for case, nom in zip(cases, exemples):
        nuits = [(d, t) for d, t in parkings[nom] if d.hour == 4]
        case.plot([d for d, t in nuits], [t for d, t in nuits], color=BLEU, linewidth=1.5)
        case.set_title(f"{nom} (écart type : {derive_nuit(parkings[nom]):.0f} points)", fontsize=11)
        case.set_ylim(0, 100)
        case.set_ylabel("Taux à 4 h (%)")
        case.grid(color="#eeeeee")
    fig.suptitle("Compteurs qui dérivent : la nuit, le taux devrait rester stable comme à Comédie")
    fig.tight_layout()
    enregistrer("annee_derive_compteurs")


def graphique_profils(parkings, noms):
    """Journée type de chaque parking : semaine et week-end."""
    colonnes = 4
    rangees = (len(noms) + colonnes - 1) // colonnes
    fig, cases = plt.subplots(rangees, colonnes, figsize=(14, 2.5 * rangees), sharex=True, sharey=True)
    cases = cases.flatten()
    for case, nom in zip(cases, noms):
        semaine = moyenne_par([p for p in parkings[nom] if p[0].weekday() < 5], lambda d: d.hour)
        weekend = moyenne_par([p for p in parkings[nom] if p[0].weekday() >= 5], lambda d: d.hour)
        case.plot(list(semaine), list(semaine.values()), color=BLEU, linewidth=2, label="lundi à vendredi")
        case.plot(list(weekend), list(weekend.values()), color=ORANGE, linewidth=2,
                  linestyle="--", label="samedi et dimanche")
        case.set_title(nom, fontsize=11)
        case.set_ylim(0, 100)
        case.set_xticks([0, 6, 12, 18, 23], ["0h", "6h", "12h", "18h", "23h"])
        case.grid(color="#eeeeee")
    for case in cases[len(noms):]:
        case.axis("off")
    fig.suptitle(f"Journée type de chaque parking : taux d'occupation moyen (%), année {ANNEE}", fontsize=14)
    lignes, textes = cases[0].get_legend_handles_labels()
    fig.legend(lignes, textes, loc="upper center", bbox_to_anchor=(0.5, 0.968), ncol=2, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    enregistrer("annee_journee_type")


if __name__ == "__main__":
    parkings = lire_historique()
    resultats = bilan_annee(parkings)
    noms = [r["nom"] for r in resultats]

    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(f"{DOSSIER_RESULTATS}/bilan_annee.csv", "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=resultats[0].keys(), delimiter=";")
        ecrivain.writeheader()
        ecrivain.writerows(resultats)

    semaine, tous_les_jours = range(5), range(7)
    par_mois = graphique_couleurs(
        tableau_par(parkings, noms, lambda d: d.month, range(1, 13)), noms, MOIS,
        f"Taux d'occupation moyen par mois, année {ANNEE}", "annee_par_mois", "Taux moyen (%)")
    par_jour = graphique_couleurs(
        tableau_par(parkings, noms, lambda d: d.weekday(), range(7)), noms, JOURS,
        f"Taux moyen par jour de la semaine, {ANNEE}", "annee_par_jour", "Taux moyen (%)")
    act_mois = graphique_couleurs(
        tableau_activite(parkings, noms, lambda j: j.month, range(1, 13), semaine), noms, MOIS,
        f"Activité par mois : hausse du taux entre 4 h et 14 h, lundi à vendredi, {ANNEE}",
        "annee_activite_mois", "Points de taux gagnés entre 4 h et 14 h", 70)
    act_jour = graphique_couleurs(
        tableau_activite(parkings, noms, lambda j: j.weekday(), range(7), tous_les_jours), noms, JOURS,
        f"Activité par jour : hausse entre 4 h et 14 h, {ANNEE}",
        "annee_activite_jour", "Points de taux gagnés entre 4 h et 14 h", 70)
    graphique_derive(parkings)
    graphique_saturation(resultats)
    graphique_profils(parkings, noms)

    for r in resultats:
        print(f"{r['nom']:25} moyenne {r['moyenne']:5} %   pointe {r['heure_de_pointe']:>3} "
              f"({r['taux_a_la_pointe']} %)   saturé {r['jours_satures']:3} jours sur {r['jours_releves']}")
    print("Ensemble : moyenne", round(moyenne([r["moyenne"] for r in resultats]), 1), "%")
    print("Compteurs qui dérivent :", [r["nom"] for r in resultats if r["compteur_fiable"] == "non"])
    print("Activité par mois :", dict(zip(MOIS, [round(x, 1) for x in act_mois])))
    print("Activité par jour :", dict(zip(JOURS, [round(x, 1) for x in act_jour])))
    print("Par mois :", dict(zip(MOIS, [round(x, 1) for x in par_mois])))
    print("Par jour :", dict(zip(JOURS, [round(x, 1) for x in par_jour])))
