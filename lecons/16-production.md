# Étape 16 · Mettre en production

## Le problème

En dev, on travaille sur quatre mois et on peut tout casser. En production, il y a trente-quatre mois et des
gens qui lisent.

## Les notions

**Charger l'historique (backfill).** Le même code, avec une autre liste de mois. Si le passage à l'échelle demande
de réécrire le code, c'est que le code n'était pas prêt.

**Exploiter.** Quatre questions doivent avoir une réponse écrite avant l'ouverture :

| Question | Réponse ici |
| --- | --- |
| Comment sait-on que ça marche ? | Neuf contrôles par mois, alerte de fraîcheur |
| Qui est prévenu ? | L'adresse `alert_email` du bundle |
| Comment répare-t-on ? | Repair run, ou reconstruction depuis Bronze |
| Combien ça coûte ? | `system.billing.usage`, ou le portail Azure |

**Ne rien laisser allumé.** Le warehouse s'arrête après 5 minutes. Le pipeline et les jobs ne tournent que
lorsqu'il y a du travail. Aucun modèle n'est servi en continu.

## Les résultats

@@PROD@@

## Ce qui a vraiment mal tourné ici

Après la correction de la règle sur le fournisseur 7, Silver a été reconstruite, mais pas Gold : la commande ne
rafraîchit que les tables qu'on lui nomme. Les deux couches ne disaient plus la même chose. Les contrôles ont
arrêté le job, avec 46 échecs sur 306. Sans eux, le tableau de bord aurait affiché d'anciens chiffres, et tout
aurait semblé normal.

## Présenter le projet

En entretien, racontez une décision et non une liste d'outils. Par exemple : « 0,03 % de lignes aberrantes
faussaient la distance moyenne de 42 %. Voici comment je l'ai vu et ce que j'ai décidé. »

## Exercices

1. Simulez l'arrivée d'un nouveau mois : que se passe-t-il, dans quel ordre, sans aucun clic ?
2. Rédigez la note d'une demi-page que vous laisseriez à la personne qui vous remplace.
3. Supprimez `taxi_dev`, puis reconstruisez-le. Combien de commandes vous faut-il ?

## Questions d'entretien

- Comment faites-vous un backfill sans gêner les utilisateurs ?
- Qu'est-ce qui vous réveillerait la nuit dans cette plateforme ?
- Que feriez-vous différemment avec cent fois plus de données ?
