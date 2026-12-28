# Étape 12 · Déployer automatiquement

## Le problème

« Ça marche chez moi » n'est pas une livraison. Entre une modification et la production, il faut des tests et un
chemin toujours identique.

## Les notions

**Un bundle, plusieurs cibles.** Le même code va en dev et en prod. Seules les variables changent : catalogue,
mois à charger, période de test du modèle.

| | dev | prod |
| --- | --- | --- |
| `mode` | `development` | `production` |
| Noms | Préfixés par votre nom | Propres |
| Horaires et déclencheurs | En pause | Actifs |
| Données | 4 mois | 34 mois |
| Lab | Oui | Non |

**Le chemin d'une modification**

1. Une branche, une pull request.
2. `ci.yml` vérifie le style, puis lance les tests, Delta compris.
3. La fusion dans `main` déclenche `deploy.yml`, qui déploie en prod.

**Sans mot de passe.** GitHub prouve son identité à Azure avec un jeton signé qui dure quelques minutes (OIDC),
et Azure ouvre la porte de Databricks. Aucun secret n'est enregistré, donc aucun ne peut fuiter. La mise en place, à faire une fois, est dans
`docs/deployment.md`.

## Commandes utiles

```bash
databricks bundle validate -t dev      # la configuration est-elle correcte ?
databricks bundle plan -t dev          # qu'est-ce qui va changer ?
databricks bundle deploy -t dev        # appliquer
databricks bundle run -t dev lakehouse # lancer un job
```

## Ce qui a vraiment mal tourné ici

- Une indentation cassée dans un fichier de job. Le bundle entier refusait de se charger.
- Une option qui n'accepte plus les virgules : `--full-refresh 'table1 table2'`, avec un espace.
- Le tout premier déploiement de prod a échoué à moitié : le pipeline voulait un catalogue qui n'existait pas
  encore, et Genie refusait des tables absentes. D'où `scripts/first_deployment.sh`, qui respecte l'ordre.
- Le bundle a prévenu que `/Workspace/Shared` est modifiable par tous. Le code de production a maintenant son
  propre dossier.

- La console du compte Databricks refuse les comptes Microsoft personnels, comme une adresse Gmail. La confiance
  envers GitHub passe donc par une inscription d'application dans Azure.
- Premier déploiement automatique : refusé, car l'identité n'avait pas le droit d'entrer dans l'espace de travail
  (`workspace-access`). Prouver qui on est et avoir le droit d'agir sont deux choses différentes.
- Deuxième essai : l'outil voulait donner la propriété des jobs à l'identité qui déploie, ce que seul un
  administrateur peut faire. La solution facile était de la rendre administratrice. La bonne est d'écrire le
  propriétaire dans `databricks.yml`.

Le premier cas est maintenant attrapé par `tests/test_bundle.py`, en une fraction de seconde.

## Exercices

1. Cassez un test exprès et ouvrez une pull request. Que voyez-vous sur GitHub ?
2. Lancez `bundle plan` après avoir renommé un job. Est-il renommé, ou supprimé puis recréé ?
3. Ajoutez une cible `test` déployée à chaque pull request.

## Questions d'entretien

- Pourquoi ne pas modifier un job directement dans l'interface de production ?
- Qu'apporte OIDC par rapport à un jeton enregistré dans GitHub ?
- Comment revenir en arrière après un mauvais déploiement ?
- Pourquoi l'identité qui déploie ne doit-elle pas être administratrice ?
