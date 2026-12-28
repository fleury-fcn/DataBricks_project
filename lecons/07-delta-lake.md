# Étape 7 · Delta Lake en profondeur

## Le problème

Une table de données est modifiée par plusieurs programmes, parfois en même temps, parfois par erreur. Il faut
pouvoir revenir en arrière, savoir ce qui a changé et rester rapide.

## Les notions

**Une table Delta = des fichiers Parquet + un journal.** Chaque écriture ajoute une version au journal. Les
anciens fichiers restent quelque temps : c'est ce qui permet de lire le passé.

| Besoin | Commande |
| --- | --- |
| Voir l'histoire | `DESCRIBE HISTORY t` |
| Lire une ancienne version | `SELECT ... FROM t VERSION AS OF 3` |
| Annuler une erreur | `RESTORE TABLE t TO VERSION AS OF 3` |
| Lire seulement les changements | `table_changes('t', 4)`, si le Change Data Feed est activé |
| Regrouper les petits fichiers | `OPTIMIZE t` |
| Effacer les vieux fichiers | `VACUUM t` (7 jours de conservation par défaut) |

**Liquid clustering.** `CLUSTER BY (colonne)` range ensemble les lignes proches. Une requête filtrée sur cette
colonne lit moins de fichiers. On peut changer de colonne sans réécrire toute la table.

## Ce que nous avons mesuré

Même requête, mêmes 12,5 millions de lignes, médiane de cinq passages :

| Rangement | Fichiers | Taille | Temps médian |
| --- | ---: | ---: | ---: |
| Mélangé | 13 | 362,5 Mo | 0,668 s |
| Regroupé par zone | 4 | 338,1 Mo | 0,551 s |

Le gain est réel mais modeste : 17 %. **À cette taille, le regroupement n'est pas ce qui rend la requête
rapide.** Il devient décisif quand une table fait des centaines de fichiers et qu'on en évite la plupart. Dire
« j'ai mesuré, le gain est faible, voici pourquoi » vaut mieux que réciter que le clustering accélère tout.

## Ce qui a vraiment mal tourné ici

`RESTORE` échouait avec `ConcurrentWriteException`. Personne d'autre ne travaillait pourtant sur la table.
Le coupable était Databricks : juste après une écriture, il compacte les petits fichiers en arrière-plan. Son
commit passait avant le nôtre, et Delta refusait le second plutôt que de perdre des données.

Première tentative : désactiver `autoCompact` sur la table. Cela n'a pas suffi. Solution retenue :
`sql_with_retry`, qui recommence. C'est sans danger, car une transaction refusée n'a rien modifié.

## Exercices

1. Faites un `UPDATE` faux, puis réparez-le de deux façons : `RESTORE`, puis `MERGE` depuis une ancienne version.
2. Refaites la mesure avec les 34 mois. Le gain change-t-il ?
3. Lancez `VACUUM` avec 0 heure de conservation sur une copie. Pourquoi Databricks proteste-t-il ?

## Questions d'entretien

- Comment Delta garantit-il qu'un lecteur ne voit jamais une écriture à moitié faite ?
- Quelle différence entre `OPTIMIZE` et `VACUUM` ?
- Deux jobs écrivent en même temps dans la même table : que se passe-t-il ?
