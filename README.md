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
uv sync --all-extras           # + YOLO, NER, transcription LightOn et extraction par LLM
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
| [scripts/arkindex_export_annotations.py](scripts/arkindex_export_annotations.py) | Lecture seule : exporte dans `data/` (non versionné) les zones annotées à la main dans Arkindex (`data/arkindex/annotations.json` et `.csv` : type, classes, polygone, page, dossier), les pages avec leurs métadonnées (`pages.json`), et copie les JSON de métadonnées nettoyées dans `data/metadata/`. |
| [scripts/arkindex_env.py](scripts/arkindex_env.py) | Connexion à Arkindex à partir de `.env`, utilisée par les autres scripts. |
| [scripts/lighton_transcription.py](scripts/lighton_transcription.py) | Transcrit les pages avec LightOnOCR-3-4B (GPU conseillé) : un `.md` par page dans `outputs/<dossier>_ocr/`. |
| [scripts/extraction_info_texte.py](scripts/extraction_info_texte.py) | Extrait sujet, type, personnes et lieux de chaque transcription avec Gemma 4 servi par Ollama : un JSON par page dans `outputs/<dossier>_analyses/`. |
| [scripts/ner_extraction_emigres.py](scripts/ner_extraction_emigres.py) | Émigrés, autre version de l'extraction : Mistral (Ollama ou API) avec les émigrés attendus du dossier dans le prompt, sortie validée et normalisée, `resume.csv` + `pages.csv` dans `outputs/resultats_<modèle>_<dossier>/` (entrée de `enrichir_metadata.py`). |
| [scripts/enrichir_metadata.py](scripts/enrichir_metadata.py) | Émigrés : aligne les personnes extraites par LLM (`resume.csv`, `pages.csv`) sur les émigrés attendus (`resume_aligne.csv`), puis enrichit chaque dossier de `2_emigres_normalized.json` avec l'extraction (`2_emigres_enrichi.json`). |
| [scripts/ner_exporter_sets.py](scripts/ner_exporter_sets.py) | Émigrés : exporte `2_emigres_enrichi.json` en deux CSV à plat, `set_pages.csv` (une ligne par image) et `set_personnes.csv` (une ligne par personne). |

Récupérer les labellisations et les métadonnées nettoyées (dans `data/`, ignoré par git) :

```bash
uv run python scripts/arkindex_export_annotations.py                    # zones manuelles seulement
uv run python scripts/arkindex_export_annotations.py --include-workers  # + régions Kraken
```

Ordre d'exécution pour les métadonnées :

```bash
uv run python scripts/normalize_metadata.py
uv run python scripts/arkindex_metadata.py                     # simulation + rapport
uv run python scripts/arkindex_metadata.py --apply --limit 5   # essai sur 5 pages
uv run python scripts/arkindex_metadata.py --apply             # toutes les pages
```

Transcription puis extraction d'informations (Émigrés, Bouches-du-Rhône par défaut ; `--images`
et `--input` pour un autre dossier) :

```bash
uv sync --extra lighton_transcription --extra extraction_info_text
uv run python scripts/lighton_transcription.py   # images de PICTORIA_DATA_DIR -> outputs/…_ocr/
ollama serve & ollama pull gemma4                 # LLM local
uv run python scripts/extraction_info_texte.py   # outputs/…_ocr/ -> outputs/…_analyses/
```

NER des émigrés avec Mistral, guidé par les métadonnées, puis enrichissement des dossiers et
export à plat (résultats livrés : `outputs/2_emigres_enrichi.json`, `outputs/set_pages.csv`,
`outputs/set_personnes.csv`, à partir de `outputs/resultats_mistral-small-latest_…/`) :

```bash
uv sync --extra ner_emigres
uv run python scripts/ner_extraction_emigres.py --backend mistral   # MISTRAL_API_KEY dans .env ; sans --backend : mistral-nemo via Ollama
R=outputs/resultats_mistral-small-latest_F_7_4954_3_BouchesduRhone_ocr
uv run python scripts/enrichir_metadata.py $R    # -> $R/resume_aligne.csv, $R/2_emigres_enrichi.json
uv run python scripts/ner_exporter_sets.py $R    # -> $R/set_pages.csv, $R/set_personnes.csv
```

Les JSON produits s'ouvrent dans le visualiseur [htr_frontend/](htr_frontend/README.md)
(React + Vite, Node.js 20 ou plus : `cd htr_frontend && npm install && npm run dev`).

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

La présentation finale (10 minutes) est `presentation/PictorIA_2026_Emigres_Surete.odp`. Sa version
longue, avec tous les chiffres et les réserves, est
[presentation/version_longue.md](presentation/version_longue.md).

## Clustering

La typologie des pages a été faite avec [Panoptic](https://github.com/CERES-Sorbonne/Panoptic),
une application autonome, installée à part :

```bash
uv tool install panoptic
panoptic
```
