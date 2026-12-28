# Étape 15 · Prévoir la demande

## Le problème

Combien de courses demain à 18 h devant Penn Station ? Un modèle peut répondre. Encore faut-il prouver qu'il
fait mieux qu'une règle de trois.

## Les notions

**Commencer par une prévision naïve.** Deux références, calculables en une ligne : la même heure la semaine
dernière, et la moyenne des quatre dernières semaines à la même heure. Un modèle qui ne les bat pas ne sert à
rien, quel que soit son nom.

**Ne jamais voir le futur.** Trois précautions :

- On coupe par date : on apprend sur le passé, on juge sur la suite. Un découpage au hasard mélangerait les deux.
- Chaque variable est connue la veille : le nombre de courses 1, 7, 14, 21 et 28 jours avant.
- Même le choix des 50 zones suivies n'utilise que les données d'avant la période de test.

**Une heure sans course est une donnée.** Elle est absente de la table source. Il faut remettre des zéros, sinon
le modèle croit que la demande n'est jamais nulle.

**WAPE** = somme des erreurs / somme de la demande. 15 % se lit « on se trompe de 15 courses sur 100 ». Le
pourcentage d'erreur classique explose quand la demande est proche de zéro.

**MLflow** garde chaque essai : paramètres, mesures, modèle. **Le registre** donne un nom et des versions. L'alias
`champion` désigne la version utilisée : le job de prédiction ne connaît que lui.

## Les résultats

| Prévision | Dev : 5 semaines pour apprendre | Production : 31 mois pour apprendre |
| --- | ---: | ---: |
| Notre modèle | 17,00 % | **14,68 %** |
| Moyenne des 4 dernières semaines | **16,48 %** | 17,68 % |
| Même heure la semaine dernière | 18,95 % | 18,75 % |

Erreur WAPE, sur 50 zones et des jours jamais vus : du 4 au 31 mars 2024 en dev, septembre et octobre 2026 en
production.

Ces chiffres de dev datent de la première exécution. Ils bougent un peu à chaque changement de règles.

**En dev, le modèle a perdu.** Il n'a pas été promu, et c'est la barrière automatique qui l'a décidé. En
production, avec 31 mois d'exemples, il réduit l'erreur de 17 % par rapport à la meilleure prévision simple. Le
code est le même : c'est la quantité d'histoire qui a changé.

Le tableau de bord montre où il se trompe le plus : il prévoit trop de courses du 1er au 7 septembre 2026,
jour de *Labor Day*. Les jours fériés ne font pas partie de ses entrées : c'est le premier exercice ci-dessous.

## Option : un assistant sur la documentation

`notebooks/15_ask_the_docs.py` répond aux questions à partir des documents du projet, et cite ses sources :
c'est du RAG, *retrieval-augmented generation*. On découpe les textes, on calcule un vecteur par passage, on
cherche les cinq passages les plus proches, puis un modèle rédige.

- **Pas de serveur allumé.** Les vecteurs sont dans une table Delta et la recherche est une requête SQL.
- **Il est noté.** Huit questions, dont deux sans réponse dans les documents. Résultat : 7 bonnes réponses sur 8,
  et la bonne source 8 fois sur 8. L'erreur : il a dit « je ne sais pas » à une question dont la réponse existait.
  Il n'a rien inventé.

## Ce qui a vraiment mal tourné ici

La tâche de prédiction cherchait toujours un `champion`. Le jour où aucun modèle n'a mérité ce titre, elle est
tombée en erreur. « Pas de champion » est une situation normale : elle le dit maintenant et s'arrête proprement.

## Exercices

1. Ajoutez les jours fériés américains. Le gain vaut-il la complexité ?
2. Quelles zones sont les plus mal prévues ? Sont-elles aussi les plus petites ?
3. Remplacez le découpage par date par un découpage au hasard. Le score s'améliore : pourquoi est-ce un piège ?

## Questions d'entretien

- Comment prouvez-vous qu'un modèle est utile ?
- Qu'est-ce qu'une fuite de données ? Donnez un exemple discret.
- Votre modèle perd contre la moyenne. Que dites-vous à votre responsable ?
