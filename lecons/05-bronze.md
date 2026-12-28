# Étape 5 · Bronze

## Le problème

De nouveaux fichiers arrivent chaque mois. Il faut charger seulement les nouveaux, et survivre au jour où la
source ajoute une colonne. Ce jour est arrivé : `cbd_congestion_fee` apparaît dans les fichiers de 2025.

## Les notions

**Bronze est une copie fidèle.** On ne corrige rien, on ajoute seulement la provenance : `source_month`,
`_source_file`, `_ingested_at`. Une correction faite trop tôt efface la preuve de ce qu'on a reçu.

**Auto Loader** lit un dossier comme un flux. Un **checkpoint** retient les fichiers déjà lus.
`trigger(availableNow=True)` lit ce qui est nouveau, puis s'arrête : le code est celui d'un flux, le coût est
celui d'un traitement ponctuel.

**Évolution de schéma.** Avec `addNewColumns`, une nouvelle colonne arrête volontairement le flux après avoir
enregistré le nouveau schéma. Le démarrage suivant réussit. Il faut donc que quelque chose relance : ici, le
job (`max_retries: 2`).

**Données sauvées.** Une valeur qui n'a pas le type prévu va dans `_rescued_data` au lieu de disparaître. Cette
colonne doit rester vide, et un contrôle le vérifie.

| | Auto Loader | `COPY INTO` |
| --- | --- | --- |
| Beaucoup de fichiers | Oui | Moins adapté |
| Colonnes qui changent | Suivies | Limité |
| Simplicité | Il faut un checkpoint | Une commande SQL |
| Ici | Les courses | Les zones |

## Dans le code

`trips_reader_options` dans `src/taxi/bronze.py` sert au notebook et au pipeline : une seule définition.

## Ce qui a vraiment mal tourné ici

La première version attrapait l'erreur de nouvelle colonne avec `try / except` et relançait elle-même. Les
données étaient bonnes, mais Databricks marquait quand même la tâche en échec : « Some streams terminated
before this command could finish ». Un flux tombé fait échouer la cellule, même si Python a géré l'erreur. La
bonne solution est la plus simple : laisser échouer, et laisser le job relancer.

## Exercices

1. Supprimez le dossier du checkpoint et relancez. Combien de lignes obtenez-vous, et pourquoi ?
2. Remplacez `addNewColumns` par `rescue`. Où va la nouvelle colonne ?
3. Forcez `VendorID STRING` dans les indications de type et regardez `_rescued_data`.

## Questions d'entretien

- Que contient un checkpoint ? Que se passe-t-il s'il est perdu ?
- Quand choisir `COPY INTO` plutôt qu'Auto Loader ?
- Pourquoi ne pas nettoyer les données dès Bronze ?
