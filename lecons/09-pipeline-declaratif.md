# Étape 9 · Pipeline déclaratif

## Le problème

Les notebooks du lot B marchent, mais c'est nous qui gérons l'ordre, les checkpoints, les reprises et ce qui
doit être recalculé. Un pipeline déclaratif demande seulement : « voici les tables que je veux ».

## Les notions

| Objet | Quand | Ici |
| --- | --- | --- |
| Table de streaming | Des lignes s'ajoutent sans cesse | `bronze.trips_raw`, `silver.trips_quarantine` |
| Vue matérialisée | Un résultat à garder à jour | Toutes les tables Gold |
| Vue temporaire | Une étape interne | `trips_flagged` |

**Expectations.** Des règles de qualité attachées à une table. Trois effets possibles : compter, écarter la
ligne, arrêter le pipeline. Ici on compte, car les lignes rejetées partent déjà en quarantaine.

**AUTO CDC** remplace le `MERGE` écrit à la main. On donne la clé et l'ordre des versions, Databricks fait le
reste, y compris l'historique de type 2.

**Déclenché ou continu.** Un pipeline déclenché traite ce qui est nouveau puis s'arrête. Un pipeline continu
reste allumé, et se paie en continu. Pour un fichier par mois, le choix est vite fait.

## À la main ou déclaratif ?

| | À la main (lot B) | Pipeline (lot C) |
| --- | --- | --- |
| Ordre des tables | On l'écrit | Déduit du code |
| Checkpoints | On les gère | Gérés |
| Doublons | `MERGE` + `row_number` | AUTO CDC |
| Recalcul de Gold | Tout, à chaque fois | Seulement le nécessaire quand c'est possible |
| Débogage pas à pas | Facile | Plus difficile |

`notebooks/09_compare_lab_and_pipeline.py` compare les deux résultats ligne par ligne dans dix tables. C'est la
meilleure preuve qu'une réécriture n'a rien cassé.

## Ce qui a vraiment mal tourné ici

**`DELTA_FEATURES_REQUIRE_MANUAL_ENABLEMENT: timestampNtz`.** Les heures de la TLC sont des heures locales sans
fuseau. Une table de pipeline doit activer cette fonction de Delta : voir `LOCAL_TIME_FEATURE` dans
`src/taxi/schemas.py`. Le notebook du lot B n'avait pas ce problème, car `CREATE TABLE AS SELECT` l'active seul.

**Colonne perdue en route.** On ajoutait `_ingested_at` après avoir sélectionné d'autres colonnes, en allant la
rechercher dans le DataFrame d'origine. Spark refuse. Il faut la garder dès la sélection.

## Exercices

1. Ouvrez la page du pipeline et trouvez le nombre de lignes qui cassent chaque règle.
2. Changez une expectation en `expect_or_drop`. Quel contrôle de bout en bout échoue ?
3. Écrivez `kpi_daily` en SQL (`CREATE OR REFRESH MATERIALIZED VIEW`) à la place de Python.

## Questions d'entretien

- Quelle différence entre une table de streaming et une vue matérialisée ?
- Pourquoi `silver.trips` ne peut-elle pas être lue comme un simple flux d'ajouts ?
- Dans quel cas préférez-vous un notebook à un pipeline déclaratif ?
