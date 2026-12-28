# Étape 14 · Restituer

## Le problème

Une table parfaite que personne ne regarde ne sert à rien. Chaque public a son outil : un tableau de bord pour
suivre, Genie pour poser une question imprévue, une alerte pour ne pas avoir à regarder.

## Les notions

**Une question par graphique.** Le titre dit ce qu'on regarde, et l'axe porte son unité.

| Question | Forme choisie | Pourquoi |
| --- | --- | --- |
| Combien au total ? | Chiffre seul | Un graphique n'ajouterait rien |
| Comment ça évolue ? | Ligne | Le temps va de gauche à droite |
| Quelles zones dominent ? | Barres horizontales, triées | Les noms sont longs |
| À quels moments ? | Carte de chaleur jour × heure | Deux dimensions, une intensité |
| Effet du péage ? | Deux lignes, dedans et dehors | Le second groupe sert de témoin |

**Le tableau de bord est du code.** `scripts/build_dashboard.py` écrit le fichier JSON. On relit une
modification comme n'importe quel code, et dev et prod ont le même tableau de bord sur des données différentes.

**Genie** traduit une question en SQL. Il répond bien si les tables sont peu nombreuses et bien commentées, si
les indicateurs ont une définition unique (la metric view) et s'il a des exemples. Il ne voit que Gold.

**L'alerte de fraîcheur** prévient si la dernière course chargée date de plus de 100 jours. La source a déjà deux
mois de retard, donc un seuil de 24 heures sonnerait en permanence. Une alerte qui sonne trop est une alerte
qu'on ignore.

## Exercices

1. Posez à Genie : « Quel est le ticket moyen à Manhattan ? », puis vérifiez avec une requête.
2. Posez-lui une question piège : « Combien de pourboires en espèces ? ». Que devrait-il répondre ?
3. Ajoutez au tableau de bord un filtre par quartier.

## Questions d'entretien

- Comment vérifiez-vous un chiffre affiché dans un tableau de bord ?
- Quand un tableau de bord n'est-il pas la bonne réponse ?
- Comment éviter que deux équipes aient deux définitions du chiffre d'affaires ?
