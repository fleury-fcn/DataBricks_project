# Étape 3 · Télécharger sans doublon

## Le problème

La TLC publie un fichier par mois, avec environ deux mois de retard. Le programme doit pouvoir être relancé
n'importe quand : après une coupure, par erreur, ou parce qu'un mois est sorti.

## Les notions

**Volume.** Un dossier de fichiers gouverné par Unity Catalog. On y accède par un chemin normal :
`/Volumes/taxi_dev/landing/raw_files/...`.

**Zone d'arrivée (landing).** On y garde les fichiers tels quels. Si une transformation est fausse, on
reconstruit tout sans redemander les données à la source.

**Vérifier avant de déposer.** Le fichier est écrit sur le disque local, sa taille est comparée à celle annoncée
par le serveur, puis il est copié dans le volume. Sans cela, le chargement suivant pourrait lire un fichier à
moitié arrivé.

**Table d'audit.** `ops.ingestion_audit` garde une ligne par fichier. Le nombre de lignes vient du pied du
fichier Parquet, écrit par la TLC. C'est une référence indépendante de notre code : tous les contrôles s'y
comparent.

## Dans le code

- `fetch_file` dans `src/taxi/ingestion.py` : les trois issues possibles, `downloaded`, `already_present`,
  `not_published`.
- `notebooks/03_download.py` : le `MERGE` qui met à jour l'audit.
- `tests/test_ingestion.py` : un faux serveur permet de tester sans réseau.

## Ce qui a vraiment mal tourné ici

La première exécution s'est arrêtée sur `KeyError: 'content-length'`. Le serveur compressait le CSV à la volée
et n'annonçait plus sa taille, alors que les fichiers Parquet passaient. Le remède est l'en-tête
`Accept-Encoding: identity`, qui demande le fichier non compressé. Un test garde la trace de ce cas.

Autre piège : pour un mois qui n'existe pas encore, ce serveur répond 403 et non 404. Le code traite les deux
comme « pas encore publié ».

## Exercices

1. Coupez le téléchargement au milieu et relancez. Pourquoi le volume reste-t-il propre ?
2. La TLC corrige parfois un ancien fichier. Notre code le verrait-il ? Dans quel cas passerait-il à côté ?
3. Ajoutez les taxis verts comme deuxième jeu de données.

## Questions d'entretien

- Comment rendre un téléchargement idempotent ?
- Pourquoi garder les fichiers bruts alors que les tables existent ?
- Un job tourne deux fois en même temps par erreur : que se passe-t-il ?
