# SAÉ 15 – Traiter des données : les parkings de Montpellier

Projet de BUT R&T 1re année (IUT de Béziers), réalisé en binôme par Axel LASAGNI et Pierre FILELLA.

**Mission** : la mairie de Montpellier veut savoir si ses parkings voitures sont bien dimensionnés,
et si l'usage des parkings vélos (Vélomagg) est lié à celui de la voiture.

**Synthèse pour la mairie : [`synthese.ipynb`](synthese.ipynb)** (GitHub l'affiche directement)

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `synthese.ipynb` | Notebook de synthèse : les questions de la mairie, les graphiques et nos réponses |
| `collecte.py` | Relève les places libres des parkings voitures et des stations vélo (API open data Montpellier) |
| `.github/workflows/collecte.yml` | Lance `collecte.py` automatiquement toutes les 15 minutes |
| `historique.py` | Récupère les relevés passés gardés par le portail open data (voitures : un an, vélos : 4 semaines) |
| `analyse.py` | Analyse des relevés du robot : moyenne, écart type, saturation, courbes |
| `analyse_annee.py` | Analyse de l'année 2026 : mois, jours, saturation, journée type de chaque parking |
| `analyse_velos.py` | Stations Vélomagg et corrélation avec les parkings voitures |
| `graphiques/` | Graphiques produits par les programmes d'analyse |
| `resultats/` | Tableaux de résultats (CSV) |
| `donnees/voitures.csv` | Relevés des parkings voitures |
| `donnees/velos.csv` | Relevés des stations Vélomagg |
| `donnees/historique_voitures.csv` | Historique des parkings, une ligne par heure |
| `donnees/historique_velos.csv` | Historique des stations vélo, une ligne par heure |

Pour tout relancer : `pip install requests matplotlib tzdata notebook`, puis `python analyse.py`, `python analyse_annee.py` et `python analyse_velos.py`.

Source des données : https://data.montpellier3m.fr

## Nettoyage des données

- **Capteur figé** : Polygone renvoie toujours la même valeur, il est écarté.
- **Saut impossible** : si un parking gagne ou perd plus de 30 points de taux en 15 minutes, le compteur a été recalé. La journée de ce parking est écartée (Circé Odysseum, 23/12).
- **Trous de collecte** : les courbes sont coupées, et la moyenne est faite heure par heure pour que chaque heure compte autant.
- **Heures de l'historique** : l'API écrit « UTC » mais donne l'heure de Montpellier (l'heure de 2 h manque le 29/03 et est en double le 25/10). On ne convertit donc pas. Une fois cela compris, l'historique et nos relevés donnent la même chose à 0,5 point près en moyenne.
- **Décembre 2025** : écarté, deux compteurs sont mélangés pour Corum et Europa.
- **Plus de places libres que de places** : écart de moins de 10 %, on met 0 % ; au-delà, on écarte.
- **Compteurs qui dérivent** : dans 7 parkings, le taux à 4 h du matin monte peu à peu puis retombe. On utilise alors la différence entre 14 h et 4 h du même jour, qui annule l'erreur.
- **Parkings complets** : les relevés au statut `Full` sont gardés, ce sont eux qui montrent la saturation.
