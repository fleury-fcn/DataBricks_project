# Étape 10 · Orchestrer

## Le problème

Une chaîne de données a un ordre, des échecs et des horaires. Personne ne doit se lever pour cliquer.

## Les notions

**Deux jobs, un seul lien : le fichier.**

- `taxi-ingest` tourne le 5 de chaque mois et télécharge ce qui manque.
- `taxi-lakehouse` se déclenche quand un fichier arrive dans le volume.

Le second ne connaît pas le premier. On peut déposer un fichier à la main, et tout suit.

**Les tâches de `taxi-lakehouse`** : rafraîchir le pipeline, contrôler, publier la metric view, refaire la
prévision (un job appelle un autre job), rafraîchir le tableau de bord. En dev seulement, une tâche conditionnelle
compare avec le lab.

**Penser au dernier mètre.** Un tableau de bord garde ses réponses en mémoire. Les tables étaient à jour, mais
deux graphiques montraient encore les anciens chiffres. La tâche `refresh_dashboard` règle ce problème.

**Les contrôles sont une barrière.** Si un contrôle échoue, la suite ne s'exécute pas et un courriel part.

**Reprise (repair run).** Après correction, on relance seulement les tâches en échec et celles qui en dépendent.
Ce qui avait réussi n'est ni refait ni repayé.

**Réessayer, mais pas toujours.** Un réseau instable mérite un nouvel essai (`max_retries` sur le
téléchargement). Une règle de qualité cassée le sera encore dans une minute : pas de nouvel essai.

## S'entraîner à l'échec

Le seuil de rejet est un paramètre du job. En lançant avec un seuil de zéro, on provoque un vrai échec, sans
toucher au code :

```bash
databricks bundle run -t dev lakehouse --params max_quarantine_share=0
```

Puis, sur la page de l'exécution : **Repair run**, en remettant `0.10`.

## Exercices

1. Ajoutez une tâche qui envoie un résumé après succès.
2. Que se passe-t-il si deux fichiers arrivent à une minute d'écart ? Lisez `wait_after_last_change_seconds`.
3. Transformez le téléchargement en tâche `for_each` : un mois par itération.

## Questions d'entretien

- Planification horaire ou déclenchement à l'arrivée d'un fichier : comment choisir ?
- À quoi sert `max_concurrent_runs: 1` ?
- Quand un nouvel essai automatique est-il une mauvaise idée ?
