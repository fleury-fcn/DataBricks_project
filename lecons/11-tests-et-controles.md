# Étape 11 · Tester et contrôler

## Le problème

Un pipeline peut réussir et produire des chiffres faux. Il faut deux filets : un pour le code, un pour les
données.

## Les notions

| | Tests unitaires | Contrôles de données |
| --- | --- | --- |
| Question | Mon code fait-il ce que je crois ? | Les données d'aujourd'hui sont-elles saines ? |
| Quand | Avant la fusion, sur GitHub | À chaque chargement, dans Databricks |
| Données | Quelques lignes inventées | Tout |
| Où | `tests/` | `src/taxi/checks.py` |

**Sortir la logique des notebooks.** Une fonction qui reçoit un DataFrame et en rend un autre se teste en une
seconde, sans Databricks. C'est la raison d'être de `src/taxi/`.

**Tester qu'une règle attrape bien son défaut.** `test_each_defect_is_caught_by_the_right_check` construit un
petit lakehouse sain, casse une chose à la fois et vérifie que le bon contrôle réagit. Un contrôle qui ne
sonne jamais est peut-être simplement en panne.

**Une référence indépendante.** Bronze est comparé au nombre de lignes écrit par la TLC dans le fichier, pas à
notre propre comptage.

**Un seuil global peut dormir.** Sur l'historique complet, le fournisseur n° 7 envoyait une heure d'arrivée égale
à l'heure de départ pour 100 % de ses courses. Notre règle en rejetait un million. Le contrôle « moins de 10 %
de rejets par mois » n'a rien dit : on était passé de 4 à 7 %. Il fallait regarder **par fournisseur**, ce que
fait maintenant `no_vendor_mostly_rejected`. Quand un chiffre change entre dev et prod, cherchez pourquoi avant
d'être content que tout soit vert. L'histoire complète est dans `docs/quality-rules.md`.

**Delta dans les tests.** `MERGE` a besoin des bibliothèques Delta, téléchargées depuis Maven. GitHub Actions les
a ; les tests concernés ne tournent que si `TAXI_TEST_DELTA=1`.

## Exercices

1. Remplacez `>` par `>=` dans la règle `dropoff_after_pickup`. Quel test échoue ?
2. Écrivez un contrôle « aucun jour ne manque dans un mois ».
3. Trouvez une ligne de `gold.py` qu'aucun test ne protège, puis protégez-la.

## Questions d'entretien

- Comment tester du code Spark sans cluster ?
- Que faites-vous quand un contrôle de qualité échoue en production ?
- Pourquoi enregistrer les résultats des contrôles dans une table ?
