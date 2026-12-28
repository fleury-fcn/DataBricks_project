# Votre projet, en vous inspirant de celui-ci

Copier ce dépôt en changeant les noms n'apprend rien. Reprenez la **démarche**, sur d'autres données.

## Choisir les données

Un bon sujet coche au moins quatre cases :

- [ ] De nouveaux fichiers ou de nouvelles lignes arrivent régulièrement.
- [ ] La structure a changé au moins une fois.
- [ ] Les données ont de vrais défauts.
- [ ] Une vraie question se pose, dont vous ne connaissez pas la réponse.
- [ ] Vous pouvez l'expliquer à quelqu'un en une phrase.

Quelques pistes ouvertes : Open Food Facts (des produits modifiés chaque jour, parfait pour l'historique des
changements), les prix des carburants en France, la qualité de l'air, les consultations de pages de Wikipédia.

## Avancer dans le bon ordre

| Étape | Vous avez fini quand |
| --- | --- |
| 1. Écrire la question et trois indicateurs | Une autre personne les comprend sans vous |
| 2. Un seul fichier, de la source à un graphique | Le chiffre du graphique est vérifié à la main |
| 3. Relancer sans doublon | Deux exécutions donnent le même nombre de lignes |
| 4. Explorer, puis écrire les règles de qualité | Chaque seuil s'appuie sur un chiffre mesuré |
| 5. Deux ou trois fichiers, dont un qui a changé de structure | Rien n'est tombé dans `_rescued_data` |
| 6. Sortir la logique des notebooks, et la tester | Casser une règle fait échouer un test |
| 7. Pipeline et job | Un échec provoqué exprès s'arrête au bon endroit |
| 8. Bundle, puis GitHub Actions | Un ami peut tout redéployer avec le README |
| 9. Tout l'historique | Vous avez cherché ce qui change par rapport au petit échantillon |
| 10. Tableau de bord, droits, documentation | Vous présentez le projet en cinq minutes |

L'étape 2 est la plus importante. Une chaîne complète et minuscule vaut mieux que dix morceaux parfaits.

## Ce que ce projet a appris en se trompant

1. Un serveur qui compresse et n'annonce plus la taille du fichier : [leçon 3](03-ingestion.md).
2. Un flux qui s'arrête exprès quand une colonne apparaît : [leçon 5](05-bronze.md).
3. 0,03 % de lignes qui faussent une moyenne de 42 % : [leçon 4](04-exploration-et-regles.md).
4. Une médiane approchée qui change d'une exécution à l'autre : [leçon 8](08-gold.md).
5. Un modèle qui perd contre une moyenne, faute d'historique : [leçon 15](15-prevision.md).
6. Un million de vraies courses rejetées sans qu'aucun voyant ne s'allume : [leçon 11](11-tests-et-controles.md).

Tenez le même journal. En entretien, ces six lignes valent plus que la liste des outils.
