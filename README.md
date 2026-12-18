# SAÉ 15 – Traiter des données : les parkings de Montpellier

Projet de BUT R&T 1re année (IUT de Béziers), réalisé en binôme par Axel LASAGNI et Pierre.

**Mission** : la mairie de Montpellier veut savoir si ses parkings voitures sont bien dimensionnés,
et si l'usage des parkings vélos (Vélomagg) est lié à celui de la voiture.

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `collecte.py` | Relève les places libres des parkings voitures et des stations vélo (API open data Montpellier) |
| `.github/workflows/collecte.yml` | Lance `collecte.py` automatiquement toutes les 15 minutes |
| `donnees/voitures.csv` | Relevés des parkings voitures |
| `donnees/velos.csv` | Relevés des stations Vélomagg |

Source des données : https://data.montpellier3m.fr
