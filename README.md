# PictorIA 2026 : émigrés de la Révolution et fichier central de la Sûreté

Projet du hackathon PictorIA (Archives nationales, décembre 2026). Deux fonds numérisés, faits
surtout de pages manuscrites :

- **Émigrés de la Révolution** (`02_Emigres_Revolution_française`) : demandes de radiation de la
  liste des émigrés, environ 2 555 pages en noir et blanc ;
- **Fichier central de la Sûreté** (`06_Fichier_Central_Surete`) : dossiers individuels de police,
  175 pages en couleur.

Objectifs : repérer les **éphémères** (tampons, timbres, photos, empreintes, imprimés) au milieu
des pages et tirer de l'information du texte (HTR puis entités nommées).

La démarche et les résultats sont décrits dans
[presentation/version_longue.md](presentation/version_longue.md).

## Installation

Il faut [uv](https://docs.astral.sh/uv/). Python 3.12 est installé automatiquement.

```bash
git clone git@github.com:QuentinAndre11/pictoria-2026.git
cd pictoria-2026
uv sync                        # scripts Arkindex et notebooks
uv sync --extra presentation   # + python-pptx, pour générer la présentation
uv sync --all-extras           # + ultralytics (YOLO) et transformers (NER)
cp .env.example .env           # puis compléter .env
```

Variables de `.env` :

| Variable | Rôle |
| --- | --- |
| `ARKINDEX_URL` | URL de l'instance Arkindex |
| `ARKINDEX_TOKEN` | jeton API personnel (ne jamais le commiter) |
| `ARKINDEX_WORKER_RUN_ID` | WorkerRun d'un process « Local », requis pour écrire dans Arkindex |
| `PICTORIA_DATA_DIR` | dossier qui contient `02_Emigres_Revolution_française/` et `06_Fichier_Central_Surete/` |

Pour tester la connexion à Arkindex :

```bash
uv run python scripts/arkindex_env.py
```

## Données

Les images et les CSV de métadonnées ne sont **pas** dans le dépôt : ils sont fournis par les
Archives nationales. Placez-les dans le dossier indiqué par `PICTORIA_DATA_DIR`, avec cette
structure :

```text
02_Emigres_Revolution_française/
    2_emigres.csv                        # une ligne par dossier ; `image` = première page
    F_7_4954_3_BouchesduRhone/*.jpg
    F_7_5618_Seine/*.jpg
06_Fichier_Central_Surete/
    Fichier_Central_Sureté_metadonnees.csv
    JPEG/FRAN_0610_19940448_1_Dossier_<N>/*.jpg
```

Les sorties de modèles (HTR + LLM, run YOLO, rapports Arkindex) sont dans `outputs/`. Ce dossier
n'est pas versionné non plus ; il faut le récupérer auprès de l'équipe pour réexécuter les
notebooks d'analyse.

## Scripts

Tous les scripts se lancent depuis la racine du dépôt. `--help` affiche toutes les options. Les
scripts qui écrivent dans Arkindex font une **simulation** par défaut : rien n'est écrit sans
`--apply`.

| Script | Rôle |
| --- | --- |
| [scripts/normalize_metadata.py](scripts/normalize_metadata.py) | Normalise les deux CSV en JSON (un objet par dossier, liste des personnes, dates au format JJ/MM/AAAA). Les JSON sont écrits à côté des CSV. |
| [scripts/arkindex_metadata.py](scripts/arkindex_metadata.py) | Rattache chaque page Arkindex à son dossier et y ajoute les métadonnées (dossier, personnes, rang de la page). Écrit un rapport dans `outputs/`. |
| [scripts/arkindex_classes_to_types.py](scripts/arkindex_classes_to_types.py) | Donne à chaque zone annotée le type d'élément de sa classe, pour l'export YOLO. |
| [scripts/arkindex_merge_types.py](scripts/arkindex_merge_types.py) | Fusionne plusieurs types d'élément en un seul (ex. tous les tampons). |
| [scripts/arkindex_env.py](scripts/arkindex_env.py) | Connexion à Arkindex à partir de `.env`, utilisée par les autres scripts. |

Ordre d'exécution pour les métadonnées :

```bash
uv run python scripts/normalize_metadata.py
uv run python scripts/arkindex_metadata.py                     # simulation + rapport
uv run python scripts/arkindex_metadata.py --apply --limit 5   # essai sur 5 pages
uv run python scripts/arkindex_metadata.py --apply             # toutes les pages
```

Préparation des annotations pour YOLO :

```bash
uv run python scripts/arkindex_classes_to_types.py --apply
uv run python scripts/arkindex_merge_types.py --prefix tampon --target tampon --apply
```

L'entraînement YOLO lui-même a été lancé dans Arkindex (worker *YOLO Training*). Ses sorties sont
dans `outputs/yolo_sureté/`.

## Notebooks

```bash
uv run --with jupyterlab jupyter lab   # ou VS Code, avec le noyau .venv
```

| Notebook | Contenu | Entrées |
| --- | --- | --- |
| [notebooks/nettoyage_metadonnees.ipynb](notebooks/nettoyage_metadonnees.ipynb) | Journal du nettoyage des métadonnées et cas problématiques | CSV et images (`PICTORIA_DATA_DIR`) |
| [notebooks/analyse_run_yolo_surete.ipynb](notebooks/analyse_run_yolo_surete.ipynb) | Analyse du run YOLO sur la Sûreté | `outputs/yolo_sureté/` |
| [notebooks/analyse_ner_llm_emigres.ipynb](notebooks/analyse_ner_llm_emigres.ipynb) | NER par LLM (Gemma 4, Mistral Small) comparée aux métadonnées | `outputs/Analyse_lightonOCR_Gemma4/`, `outputs/resultats_mistral-…/` |

Les notebooks sont versionnés avec leurs sorties : on peut lire les résultats sans rien relancer.

## Présentation

```bash
uv sync --extra presentation
uv run python presentation/build_deck_v2.py
```

Le script produit `presentation/PictorIA_2026_Emigres_Surete_v2.pptx` à partir de
`presentation/figures/` (non versionné, comme toutes les images) et du CSV de la Sûreté.

## Clustering

La typologie des pages a été faite avec [Panoptic](https://github.com/CERES-Sorbonne/Panoptic),
une application autonome, installée à part :

```bash
uv tool install panoptic
panoptic
```
