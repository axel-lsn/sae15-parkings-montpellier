# SAÉ 15 – Traiter des données : les parkings de Montpellier

Projet de BUT R&T 1re année (IUT de Béziers), réalisé en binôme par Axel LASAGNI et Pierre.

**Mission** : la mairie de Montpellier veut savoir si ses parkings voitures sont bien dimensionnés,
et si l'usage des parkings vélos (Vélomagg) est lié à celui de la voiture.

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `collecte.py` | Relève les places libres des parkings voitures et des stations vélo (API open data Montpellier) |
| `.github/workflows/collecte.yml` | Lance `collecte.py` automatiquement toutes les 15 minutes |
| `historique.py` | Récupère les relevés passés (depuis décembre 2025) gardés par le portail open data |
| `analyse.py` | Nettoie les données, calcule moyenne, écart type et saturation, trace les graphiques |
| `graphiques/` | Graphiques produits par `analyse.py` |
| `resultats/bilan_voitures.csv` | Tableau des résultats par parking |
| `donnees/voitures.csv` | Relevés des parkings voitures |
| `donnees/velos.csv` | Relevés des stations Vélomagg |

Source des données : https://data.montpellier3m.fr

## Nettoyage des données

- **Capteur figé** : Polygone renvoie toujours la même valeur, il est écarté.
- **Saut impossible** : si un parking gagne ou perd plus de 30 points de taux en 15 minutes, le compteur a été recalé. La journée de ce parking est écartée (Circé Odysseum, 23/12).
- **Trous de collecte** : les courbes sont coupées, et la moyenne est faite heure par heure pour que chaque heure compte autant.
- **Parkings complets** : les relevés au statut `Full` sont gardés, ce sont eux qui montrent la saturation.
