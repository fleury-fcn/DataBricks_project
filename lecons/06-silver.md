# Étape 6 · Silver

## Le problème

Il faut des données propres sans perdre la trace de ce qu'on a écarté. « On a supprimé les mauvaises lignes »
n'est pas une réponse acceptable : combien, lesquelles, pourquoi ?

## Les notions

**La quarantaine.** Une ligne qui casse une règle va dans `trips_quarantine` avec la liste des règles cassées.
Le bilan doit toujours tomber juste :

```
lignes Bronze = lignes Silver + quarantaine + doublons retirés
```

**Une valeur inconnue n'est pas valide.** En SQL, `NULL > 0` ne donne ni vrai ni faux, mais `NULL`. La règle est
donc enveloppée dans `coalesce(condition, false)`. Sans cela, une distance manquante passerait pour bonne.

**Une clé calculée.** La TLC ne donne pas d'identifiant de course. On calcule une empreinte de toutes les
colonnes métier avec `xxhash64`. Deux lignes ont la même empreinte seulement si elles sont identiques. Le mois
fait partie de la clé : les comparaisons restent dans un mois, ce qui rend les collisions négligeables et le
`MERGE` plus rapide.

**`MERGE` insère seulement ce qui manque.** Relancer le notebook n'ajoute rien.

**Dimension historisée, type 2.** Quand un libellé change, on ferme l'ancienne version (`valid_to`) et on en
ouvre une nouvelle. On sait alors ce qui était vrai à une date donnée. Le `MERGE` de `src/taxi/zones.py` utilise
une astuce classique : chaque zone modifiée apparaît deux fois dans la source, une fois avec sa clé pour fermer,
une fois avec une clé vide pour insérer.

> Les corrections de zones sont **simulées**, car la vraie liste ne change pas. Elles restent dans les schémas
> `lab_*` et n'entrent dans aucun résultat.

## Dans le code

- `src/taxi/transform.py` : quatre fonctions courtes, sans nom de table, donc testables.
- `src/taxi/quality.py` : les règles, écrites une seule fois.
- `notebooks/06_silver.py` : le bilan final, avec un `assert`.

## Exercices

1. Ajoutez une règle « durée inférieure à 24 heures ». Combien de lignes passent en quarantaine ?
2. Retirez `coalesce` de `failed_rules_sql`. Quel test échoue ?
3. Écrivez la requête qui donne le nom de la zone 7 au 10 février 2024.

## Questions d'entretien

- Quelle différence entre une dimension de type 1 et de type 2 ?
- Comment dédoublonner sans identifiant ?
- Pourquoi `NULL` est-il dangereux dans une règle de qualité ?
