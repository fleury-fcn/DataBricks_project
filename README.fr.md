# NYC Taxi Lakehouse

[English](README.md) · **Français**

[![CI](https://github.com/fleury-fcn/DataBricks_project/actions/workflows/ci.yml/badge.svg)](https://github.com/fleury-fcn/DataBricks_project/actions/workflows/ci.yml)

Une plateforme de données complète sur Databricks, des fichiers publics bruts jusqu'au tableau de bord, à la
prévision et au déploiement automatique. La question de départ : **qu'est-ce qui a changé pour les taxis jaunes
de New York avec le péage urbain, entré en vigueur le 5 janvier 2025 ?**

En 2025, les courses qui touchent la zone à péage sont devenues plus rapides chacun des 12 mois : +2,1 % en
moyenne, contre +0,9 % pour toutes les autres. Ce gain n'a pas duré : de janvier à octobre 2026, les deux groupes
ont été plus lents qu'un an plus tôt. La demande a augmenté partout en 2025, mais moins dans la zone (+14,5 %)
qu'ailleurs (+23,7 %).

![Courses par jour comparées au même mois de l'année précédente](docs/images/congestion-trips.png)

*Évolution sur un an du nombre de courses par jour. En bleu, les courses qui touchent la zone ; en orange, toutes
les autres.*

Ces chiffres comparent une année à la suivante. Ils ne prouvent pas que le péage en est la cause.

## Ce que fait le projet

```mermaid
flowchart LR
    A[Fichiers de la TLC<br/>un par mois] --> B[Volume d'arrivée]
    B --> C[Bronze<br/>tel que publié]
    C --> D[Silver<br/>typé, contrôlé, unique]
    C --> Q[Quarantaine<br/>rejeté, avec les raisons]
    D --> E[Gold<br/>schéma en étoile, indicateurs]
    E --> F[Tableau de bord, Genie, alerte]
    E --> G[Prévision à un jour]
```

| Couche | Objets principaux | Ce qu'elle garantit |
| --- | --- | --- |
| Arrivée | volume `raw_files`, `ops.ingestion_audit` | Chaque fichier est complet et chargé une seule fois |
| Bronze | `trips_raw` | Autant de lignes que dans le fichier publié par la TLC |
| Silver | `trips`, `trips_quarantine`, `zones_history` | Aucune ligne ne disparaît : valide, rejetée avec une raison ou comptée comme doublon |
| Gold | `fact_trips`, trois dimensions, `congestion_impact`, `taxi_metrics` | Une seule définition par indicateur |
| ML | `demand_forecast`, `predictions_zone_hour` | Un modèle n'est utilisé que s'il bat deux prévisions simples |

## Ce que nous avons trouvé

La production contient 34 mois, de janvier 2024 à octobre 2026, soit 127 837 815 lignes sources.

- **Très peu de mauvaises lignes suffisent à fausser une moyenne.** Dans notre échantillon de quatre mois, 0,03 %
  des lignes augmentaient la distance moyenne de 42 %. L'une d'elles annonce 312 722 miles.
- **Un million de vraies courses ont failli être perdues.** Un fournisseur n'envoie jamais l'heure d'arrivée. Une
  règle qui semblait évidente rejetait toutes ses courses, et aucun indicateur ne passait au rouge. Voir
  [docs/quality-rules.md](docs/quality-rules.md).
- **La prévision se trompe de 14,7 %** de la demande sur deux mois qu'elle n'avait jamais vus. La meilleure
  prévision simple se trompe de 17,7 %. Avec seulement cinq semaines d'historique, le même modèle perdait face à
  la prévision simple et n'a pas été utilisé.

| | 2025 par rapport à 2024 | | 2026 par rapport à 2025, de janvier à octobre | |
| --- | ---: | ---: | ---: | ---: |
| | Dans la zone | Ailleurs | Dans la zone | Ailleurs |
| Courses par jour | +14,5 % | +23,7 % | −5,3 % | −3,8 % |
| Vitesse médiane | +2,1 % | +0,9 % | −4,1 % | −3,3 % |
| Montant médian payé | +2,3 % | +1,5 % | +12,4 % | +8,7 % |

« Dans la zone » signifie que la course commence ou se termine dans l'une des 38 zones officielles.

## Ce que contient le dépôt

Le code et les documents du dossier `docs/` sont en anglais, les leçons en français.

| Sujet | Où |
| --- | --- |
| Ingestion incrémentale, évolution du schéma | `src/taxi/bronze.py`, `pipelines/bronze.py` |
| Règles de qualité et leurs raisons | `src/taxi/quality.py`, [docs/quality-rules.md](docs/quality-rules.md) |
| Pipeline déclaratif, AUTO CDC, attentes de qualité | `pipelines/` |
| Les mêmes couches écrites à la main, pour comparer | `notebooks/05_bronze.py` à `08_gold.py` |
| Jobs, déclencheurs, tableau de bord, alerte, Genie, entrepôt SQL | `resources/` |
| Tests unitaires et contrôles de bout en bout | `tests/`, `src/taxi/checks.py` |
| Intégration continue et déploiement | `.github/workflows/`, [docs/deployment.md](docs/deployment.md) |
| Droits, filtre de lignes, masque de colonne | `notebooks/13_governance.py` |
| Prévision et assistant de documentation | `notebooks/15_*.py` |
| Choix de conception et ce qu'ils coûtent | [docs/architecture.md](docs/architecture.md) |
| Ce qui a été exécuté, mesuré, et ce qui reste | [docs/test-report.md](docs/test-report.md) |
| Seize leçons | [lecons/](lecons/README.md) |

## Lancer le projet

Il faut un espace de travail Databricks avec Unity Catalog et le calcul serverless, ainsi que la CLI Databricks.

```bash
git clone https://github.com/fleury-fcn/DataBricks_project && cd DataBricks_project
scripts/first_deployment.sh dev
```

Les tests tournent sur n'importe quel ordinateur avec Java 17, sans Databricks :

```bash
pip install -e ".[dev]" && pytest
```

## Données

Courses et zones : [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
(TLC). Zones du péage : [État de New York, jeu de données yfdc-w5jh](https://data.ny.gov/d/yfdc-w5jh). La TLC ne
garantit pas l'exactitude des enregistrements. Les fichiers dont le nom contient `simule` portent des corrections
inventées, utilisées seulement pour s'exercer au suivi de l'historique.

## Auteur

Fleury Niyokwizera, Data & AI Engineer · [LinkedIn](https://www.linkedin.com/in/fleury-niyokwizera)
