# Leçons

Une leçon par étape, dans l'ordre où le projet a été construit. Chacune suit le même plan : le problème, la
notion, où la lire dans le code, ce qui a réellement mal tourné ici, puis des exercices et des questions
d'entretien.

**Comment s'en servir pour votre propre projet**

1. Lisez la leçon sans ouvrir le code.
2. Écrivez votre version, sur vos données.
3. Vérifiez votre critère de fin : un chiffre, pas une impression.
4. Comparez ensuite avec le code de ce dépôt.

Le guide [Votre projet](votre-projet.md) propose des sujets et un ordre de marche.

| Étape | Leçon | Code |
| --- | --- | --- |
| 1 et 2 | [Dépôt et socle](01-02-depot-et-socle.md) | `databricks.yml`, `notebooks/02_setup.py` |
| 3 | [Télécharger sans doublon](03-ingestion.md) | `src/taxi/ingestion.py` |
| 4 | [Explorer et fixer les règles](04-exploration-et-regles.md) | `notebooks/04_explore.py`, `src/taxi/quality.py` |
| 5 | [Bronze](05-bronze.md) | `notebooks/05_bronze.py`, `src/taxi/bronze.py` |
| 6 | [Silver](06-silver.md) | `notebooks/06_silver.py`, `src/taxi/transform.py` |
| 7 | [Delta Lake en profondeur](07-delta-lake.md) | `notebooks/07_delta_deep_dive.py` |
| 8 | [Gold](08-gold.md) | `src/taxi/gold.py`, `notebooks/08_gold.py` |
| 9 | [Pipeline déclaratif](09-pipeline-declaratif.md) | `pipelines/` |
| 10 | [Orchestrer](10-orchestration.md) | `resources/*.job.yml` |
| 11 | [Tester et contrôler](11-tests-et-controles.md) | `tests/`, `src/taxi/checks.py` |
| 12 | [Déployer automatiquement](12-deploiement.md) | `databricks.yml`, `.github/workflows/` |
| 13 | [Gouverner](13-gouvernance.md) | `notebooks/13_governance.py` |
| 14 | [Restituer](14-restitution.md) | `dashboards/`, `resources/genie.yml` |
| 15 | [Prévoir la demande](15-prevision.md) | `src/taxi/forecast.py`, `notebooks/15_*.py` |
| 16 | [Mettre en production](16-production.md) | `docs/` |
