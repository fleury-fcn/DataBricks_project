# Étape 8 · Gold

## Le problème

Un analyste ne doit pas avoir à connaître les 20 colonnes de la source. Et deux tableaux de bord ne doivent pas
donner deux chiffres d'affaires différents.

## Les notions

**Le modèle en étoile.** Une table de faits au centre (`fact_trips`, une ligne par course) et des dimensions
autour (`dim_zone`, `dim_date`, `dim_payment`). Les faits portent les mesures, les dimensions portent les mots.

**Le grain.** La première question à poser : que représente une ligne ? Ici, une course valide. Tout le reste en
découle.

**Le membre inconnu.** Une course vers une zone qui n'existe pas garde sa place : elle est rattachée à la zone
264, « Unknown ». Une jointure normale l'aurait fait disparaître du total.

**Les clés sont déclarées, pas vérifiées.** Unity Catalog enregistre clés primaires et étrangères sans les
imposer. Le notebook vérifie donc l'unicité et l'absence d'orphelins avant de les déclarer. Elles servent
ensuite à Power BI et à Genie pour joindre correctement.

**La metric view.** `gold.taxi_metrics` enregistre la formule de chaque indicateur. On écrit
`MEASURE(average_ticket)` et le calcul est juste quel que soit le regroupement. C'est important pour les
moyennes : la moyenne des moyennes est presque toujours fausse.

**Comparer ce qui est comparable.** `congestion_impact` compare chaque mois au même mois de l'année précédente,
pour effacer les saisons. Il sépare les courses qui touchent la zone de péage et toutes les autres : si les deux
groupes bougent pareil, le péage n'explique rien. Les 1er au 4 janvier sont retirés de toutes les années, car le
péage a commencé le 5.

## Dans le code

`src/taxi/gold.py` : une fonction par table, qui rend du SQL. Le notebook et le pipeline exécutent le même texte.

## Ce qui a vraiment mal tourné ici

La recherche d'orphelins utilisait `spark.table(a)[colonne] == spark.table(b)[colonne]`. En serverless, chaque
appel à `spark.table` crée un nouvel objet, et Spark ne sait plus de quel tableau vient la colonne :
`CANNOT_RESOLVE_DATAFRAME_COLUMN`. Solution : renommer la clé et joindre avec `on="colonne"`.

**Une médiane qui changeait toute seule.** La comparaison de l'étape 9 a trouvé une seule table différente :
`congestion_impact`. Elle utilisait `percentile_approx`, dont le résultat dépend de l'ordre de lecture des
lignes. Les deux versions étaient « justes », mais pas identiques. Avec `median`, exacte, l'écart a disparu.
Retenez la question : ce calcul rend-il toujours le même résultat sur les mêmes données ?

## Exercices

1. Ajoutez une dimension `dim_rate_code` et sa clé étrangère.
2. Calculez le ticket moyen par quartier de deux façons : depuis `fact_trips`, puis en faisant la moyenne des
   moyennes de zone. Pourquoi les chiffres diffèrent-ils ?
3. Ajoutez une mesure « part des courses de nuit » à la metric view.

## Questions d'entretien

- Qu'est-ce que le grain d'une table de faits ?
- Pourquoi un membre « inconnu » dans une dimension ?
- Comment sauriez-vous si un écart avant / après vient vraiment du péage ?
