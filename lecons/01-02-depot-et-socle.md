# Étapes 1 et 2 · Dépôt et socle

## Le problème

Un projet fait à la main dans l'interface marche une fois, chez une personne. Personne ne peut le refaire, ni
savoir ce qui a changé. On veut l'inverse : tout ce qui définit la plateforme est dans Git, et une commande
suffit à la reconstruire.

## Les notions

**Unity Catalog range tout sur trois niveaux** : `catalogue.schéma.objet`. Un objet est une table, une vue, un
volume (des fichiers), une fonction ou un modèle.

| Niveau | Dans ce projet | À quoi il sert |
| --- | --- | --- |
| Catalogue | `taxi_dev`, `taxi_prod` | Séparer les environnements |
| Schéma | `landing`, `bronze`, `silver`, `gold`, `ml`, `ops` | Séparer les couches et les droits |
| Objet | `gold.fact_trips` | La donnée elle-même |

**Table gérée ou externe.** Une table gérée confie ses fichiers à Databricks, qui les optimise et les supprime
avec elle. Une table externe pointe vers vos fichiers. Prenez des tables gérées par défaut.

**Idempotent** : relancer ne change rien. `CREATE SCHEMA IF NOT EXISTS` l'est, `CREATE SCHEMA` ne l'est pas.
C'est la qualité la plus utile d'un script de données, parce qu'un jour il plantera au milieu.

**Bundle.** `databricks.yml` décrit les environnements. `resources/` décrit les jobs, le pipeline, le
warehouse. `databricks bundle deploy -t dev` crée tout cela dans le workspace.

## Dans le code

- `notebooks/02_setup.py` : la boucle sur les schémas, puis les deux tables de suivi.
- `src/taxi/config.py` : la classe `Lakehouse` fabrique tous les noms à partir du catalogue. Aucun nom
  d'environnement n'est écrit ailleurs.

## Ce qui a vraiment mal tourné ici

**Le dossier Git ne se synchronise pas tout seul.** Le notebook semblait « connecté à GitHub », mais il n'y
avait jamais été envoyé. Un dossier Git de Databricks attend un commit et un push, comme sur votre machine. De
plus, le push était refusé : l'application GitHub de Databricks n'était pas installée sur le dépôt.

**`databricks catalogs create` a échoué** avec « Metastore storage root URL does not exist ». Cet espace utilise
le stockage par défaut de Databricks. La commande SQL `CREATE CATALOG`, exécutée en serverless, sait s'en
servir. C'est pour cela que le socle est un notebook.

**Deux ressources avaient la même clé**, un job et un pipeline appelés tous les deux `lakehouse`. Le bundle
l'interdit. Un test (`tests/test_bundle.py`) l'empêche désormais.

## Exercices

1. Ajoutez un schéma `sandbox` et relancez le script deux fois. Que se passe-t-il la seconde fois ?
2. Créez un environnement `test` dans `databricks.yml`. Quelles variables devez-vous donner ?
3. Supprimez une table gérée, puis cherchez comment la récupérer (`UNDROP TABLE`).

## Questions d'entretien

- Quelle est la différence entre une table gérée et une table externe ?
- Pourquoi séparer dev et prod par catalogue plutôt que par schéma ?
- Que veut dire idempotent ? Donnez un exemple qui ne l'est pas.
