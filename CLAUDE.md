# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Contexte

Projet de hackathon d'une équipe de data scientists sur des fonds numérisés des Archives nationales. Objectif : repérer les **éphémères** (tracts, affiches, imprimés, cartes à jouer, dessins, portraits, photographies) cachés au milieu de dossiers individuels essentiellement manuscrits, et extraire de la valeur du texte.

Dépôt : `git@github.com:QuentinAndre11/pictoria-2026.git` (branche `main`). Le `.gitignore` exclut `.env`, `.venv/`, les images et les poids de modèles : ne jamais commiter de données.

## Environnement Python

Le projet est géré avec `uv` (Python épinglé à 3.12 via `requires-python = "==3.12.*"` dans `pyproject.toml`, + `uv.lock`). Le GPU de la machine est une RTX 3050 6 Go.

```bash
uv sync                      # dépendances de base (client Arkindex, pandas, pillow, dotenv, ipykernel)
uv sync --extra yolo         # + ultralytics (et torch)
uv sync --extra ner          # + transformers
uv sync --all-extras         # tout
uv add <paquet>              # ajouter une dépendance (ou --optional <extra> <paquet>)
uv run python script.py      # exécuter dans l'environnement
```

Panoptic est une application autonome dont les dépendances sont lourdes. Ne pas l'ajouter au `pyproject.toml` : l'installer à part avec `uv tool install panoptic`, puis le lancer avec `panoptic`.

## Pipeline prévu

1. **Clustering / typologie de pages** avec Panoptic. Si le clustering ne suffit pas, ajouter un classifieur de type de page.
2. **HTR** (reconnaissance d'écriture manuscrite) via Arkindex.
3. **Détection d'images dans les pages** : labellisation dans Arkindex, puis entraînement d'un YOLO.
4. **NER** sur le texte HTR, et classification « sensé / insensé » des images à partir de ce texte.

Identifiants Arkindex dans `.env` (modèle : `.env.example`) : `ARKINDEX_URL`, `ARKINDEX_TOKEN`, `ARKINDEX_WORKER_RUN_ID`. Ne jamais afficher ni copier le token. `PICTORIA_DATA_DIR` y fixe le dossier des données (défaut : le chemin ci-dessous). Le mode d'emploi pour l'équipe est dans `README.md` : le tenir à jour quand un script ou une commande change.

## Données

Les données sont **hors du dépôt**, sur le disque Windows. Nous sommes dans WSL, donc le chemin est :

```text
/mnt/c/Users/quent/Desktop/hackhaton/data      # (= C:\Users\quent\Desktop\hackhaton\data)
```

Les noms de dossiers et de fichiers contiennent des accents (`française`, `Sureté`) : toujours les mettre entre guillemets. Les E/S via `/mnt/c` sont lentes ; pour les traitements lourds (embeddings, entraînement), copier les images sur le système de fichiers Linux. Ignorer les fichiers `.~lock.*#` (verrous LibreOffice) et `Thumbs.db`.

### `02_Emigres_Revolution_française` (noir et blanc)

Dossiers de demandes de radiation de la liste des émigrés et de main-levée de séquestre (Révolution, Premier Empire). Environ 2 555 JPEG en niveaux de gris (1 canal, 200 dpi, environ 2560×3712).

- `F_7_4954_3_BouchesduRhone/` : 1 321 images, nommées `FRAN_0451_NNNNNN_L.jpg`
- `F_7_5618_Seine/` : 1 234 images, nommées `FRAN_F_7_5618_NNNN.jpg`
- `2_emigres.csv` (+ `.xlsx`) : colonnes `repertoire,image,cote,description,url_slv`. Il y a **une ligne par dossier** (89 au total) et `image` désigne la **première page** du dossier. Pour rattacher chaque page à son dossier, trier les fichiers d'un répertoire par nom : un dossier va de son `image` jusqu'à la page qui précède le `image` du dossier suivant. Certaines pages placées avant la première entrée ne sont rattachées à aucun dossier. `description` donne le ou les noms (plusieurs noms séparés par ` | `).

### `06_Fichier_Central_Surete` (couleur)

Dossiers individuels du fichier central de la Sûreté nationale (ancêtre de la Police). 175 JPEG en RGB (300 dpi, environ 2828×3814).

- `JPEG/FRAN_0610_19940448_1_Dossier_<N>/` : un sous-dossier par dossier individuel (seuls les dossiers 1 à 10 sont présents en local). Images nommées `FRAN_0610_NNNNNNN_L.jpg`.
- `Fichier_Central_Sureté_metadonnees.csv` (+ `.xlsx`) : colonnes `repertoire,cote,dossier,description,nbre_vues,premiere_image,derniere_image`. Le fichier compte environ 9 985 lignes, ce qui couvre bien plus que les 10 dossiers présents : faire une jointure sur `repertoire`. `description` suit le motif `Fichier central de la Sûreté. Dossier N - NOM Prénom (année-année)`.

Les deux CSV sont en UTF-8.
