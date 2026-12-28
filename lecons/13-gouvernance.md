# Étape 13 · Gouverner

## Le problème

Tout le monde ne doit pas tout voir. Et quand un chiffre surprend, il faut pouvoir dire d'où il vient.

## Les notions

**Des droits donnés à des groupes.** Quelqu'un arrive ou part : on change le groupe, pas cinquante tables.

| Groupe | Peut lire | Peut écrire |
| --- | --- | --- |
| `taxi_analysts` | `gold` | Rien |
| `taxi_engineers` | Tout | Tout |

**Trois clés pour une porte.** Lire une table demande `USE CATALOG`, `USE SCHEMA` et `SELECT`. L'oubli de l'une
des deux premières est l'erreur la plus fréquente.

**Filtre de lignes et masque de colonne.** Deux fonctions SQL attachées à la table. Elles s'appliquent partout :
notebook, tableau de bord, Power BI. L'utilisateur ne sait même pas qu'il voit une version réduite. La
démonstration est faite sur une table du lab, car les vraies données ne contiennent rien de personnel. Protéger
sans raison complique tout le monde.

**Lignage.** Unity Catalog enregistre quelle table a servi à fabriquer quelle autre, sans rien demander.
Ouvrez `gold.fact_trips`, onglet **Lineage**.

**Tables système.** `system.billing.usage` contient la consommation, `system.access.table_lineage` le lignage.
Un administrateur du compte doit en ouvrir l'accès.

## Dans le code

`notebooks/13_governance.py` applique les droits, puis **vérifie** que les analystes ne lisent que Gold. Une
règle de sécurité non vérifiée est une intention.

## Exercices

1. Ajoutez un groupe `taxi_managers` qui ne voit que `kpi_daily`. Quels droits minimum lui faut-il ?
2. Entrez dans le groupe `taxi_engineers`, puis relisez la table protégée. Combien de lignes voyez-vous ?
3. Trouvez, avec le lignage, tout ce qui casserait si l'on supprimait `silver.zones_history`.

## Questions d'entretien

- Pourquoi donner les droits à des groupes ?
- Filtre de lignes ou vue filtrée : quelle différence ?
- Un analyste dit « je ne vois pas la table ». Que vérifiez-vous, dans quel ordre ?
