# Étape 4 · Explorer et fixer les règles

## Le problème

Écrire « distance supérieure à zéro » est facile. Savoir si c'est la bonne règle, et combien de lignes elle
retire, demande de regarder les données d'abord.

## La méthode

1. **Lister les situations suspectes**, sans rien décider.
2. **Compter chacune**, par mois.
3. **Mesurer leur effet** sur les indicateurs qui comptent.
4. **Décider** : rejeter, garder en signalant, ou ne rien faire. Écrire pourquoi.

## Ce que les données ont montré

Sur 13 030 004 lignes (trois mois de 2024 et janvier 2025) :

| Situation | Lignes | Part | Décision |
| --- | ---: | ---: | --- |
| Passagers absents ou zéro | 1 422 698 | 10,9 % | Garder et signaler |
| Distance nulle ou négative | 306 657 | 2,35 % | Quarantaine |
| Montant négatif | 178 932 | 1,37 % | Quarantaine |
| Zone inconnue | 124 232 | 0,95 % | Garder, zone 264 |
| Durée supérieure à 3 h | 7 480 | 0,06 % | Quarantaine |
| Vitesse supérieure à 80 mph | 4 283 | 0,03 % | Quarantaine |

**Le piège des petits pourcentages.** Les vitesses impossibles ne sont que 0,03 % des lignes. On serait tenté de
les ignorer. Pourtant, elles font passer la distance moyenne de 3,26 à 4,64 miles, soit 42 % d'erreur. Une seule
course annonce 312 722 miles. Regardez l'effet, pas seulement la fréquence.

**Un montant négatif n'est pas une erreur au hasard.** 88 % de ces lignes ont une course jumelle avec le montant
opposé : ce sont des corrections. Le savoir change la conclusion. Nous rejetons la ligne négative, mais la
course d'origine reste, donc le chiffre d'affaires est légèrement surestimé. C'est écrit dans
`docs/quality-rules.md`, plutôt que caché.

## Ce qui a vraiment changé ici

Les quatre premières règles avaient été écrites avant l'exploration. Deux autres ont été ajoutées après :
`plausible_duration` et `plausible_speed`. Comme Bronze garde tout, il a suffi de reconstruire Silver.

## Exercices

1. Les montants supérieurs à 1 000 dollars sont 12. Regardez-les une par une. Que décidez-vous ?
2. La part des passagers absents est proche de celle des paiements « Flex Fare ». Est-ce un hasard ? Prouvez-le
   avec une requête.
3. Sur vos propres données, écrivez la liste des situations suspectes **avant** de les compter.

## Questions d'entretien

- Comment choisissez-vous un seuil de qualité ?
- Moyenne ou médiane quand il y a des valeurs extrêmes ?
- Quelle limite de vos données diriez-vous à un client sans qu'il la demande ?
