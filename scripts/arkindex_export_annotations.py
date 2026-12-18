"""Exporte les labellisations Arkindex et les métadonnées nettoyées dans `data/` (ignoré par git).

Ce que le script écrit :

    data/arkindex/pages.json          une entrée par page : dossier Arkindex, image IIIF, taille,
                                      métadonnées posées par arkindex_metadata.py
    data/arkindex/annotations.json    une entrée par zone annotée (tampon, empreintes, dates…) :
                                      type, classes, polygone, boîte englobante, page et dossier,
                                      origine (manuelle ou nom du worker)
    data/arkindex/annotations.csv     la même chose à plat (une ligne par zone, classes jointes par |)
    data/metadata/*.json              copies des JSON produits par le nettoyage des métadonnées
                                      (scripts/normalize_metadata.py) et, s'il existe,
                                      de l'enrichissement NER (outputs/2_emigres_enrichi.json)

Les zones sont tous les éléments du corpus dont le type n'est pas un dossier, une page ou un
élément de texte (lignes, mots…). Seules les zones dessinées à la main sont gardées ;
`--include-workers` ajoute celles produites par un worker (ex. régions Kraken), avec son nom dans
`source`.

Utilisation :
    uv run python scripts/arkindex_export_annotations.py
    uv run python scripts/arkindex_export_annotations.py --include-workers
    uv run python scripts/arkindex_export_annotations.py --out data --no-metadata-copy

Lecture seule : rien n'est écrit dans Arkindex.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

from arkindex_env import PROJECT_ROOT, get_client
from normalize_metadata import DEFAULT_DATA_DIR, EMIGRES_OUT, SURETE_OUT

DEFAULT_CORPUS_ID = "6b9b394a-5909-4204-a02d-25d3c2f2b6e9"  # PictorIA
DEFAULT_OUT = PROJECT_ROOT / "data"
# types qui ne sont pas des labellisations d'éphémères
NON_ANNOTATION_TYPES = {"folder", "page", "text_line", "text_zone", "word", "paragraph", "text"}
EXTRA_METADATA = [PROJECT_ROOT / "outputs" / "2_emigres_enrichi.json"]


def bbox(polygon: list[list[int]]) -> dict:
    xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
    return {"x": min(xs), "y": min(ys), "width": max(xs) - min(xs), "height": max(ys) - min(ys)}


def export_arkindex(cli, corpus: str, out: Path, include_workers: bool) -> None:
    corpus_info = cli.request("RetrieveCorpus", id=corpus)
    types = {t["slug"]: t for t in corpus_info["types"]}

    # dossiers Arkindex -> pages (ListElements ne donne pas le parent)
    folder_of: dict[str, str] = {}
    for folder in cli.paginate("ListElements", corpus=corpus, type="folder", page_size=500):
        for child in cli.paginate("ListElementChildren", id=folder["id"], type="page", recursive=True, page_size=500):
            folder_of[child["id"]] = folder["name"]

    pages = []
    page_by_image: dict[str, dict] = {}
    for el in cli.paginate("ListElements", corpus=corpus, type="page", with_zone=True,
                           with_metadata=True, page_size=500):
        image = el["zone"]["image"]
        page = {
            "id": el["id"],
            "name": el["name"],
            "folder": folder_of.get(el["id"]),
            "image_id": image["id"],
            "image_url": image["url"],
            "width": image["width"],
            "height": image["height"],
            "metadata": [{"name": m["name"], "type": m["type"], "value": m["value"]}
                         for m in (el.get("metadata") or [])],
        }
        pages.append(page)
        page_by_image[image["id"]] = page
    print(f"{len(pages)} pages, dont {sum(p['folder'] is not None for p in pages)} rattachées à un dossier")

    annotations = []
    for slug in sorted(set(types) - NON_ANNOTATION_TYPES):
        for el in cli.paginate("ListElements", corpus=corpus, type=slug, with_zone=True,
                               with_classes=True, page_size=500):
            if not include_workers and el["worker_run"] is not None:
                continue
            zone = el["zone"]
            page = page_by_image.get(zone["image"]["id"], {})
            annotations.append({
                "id": el["id"],
                "type": slug,
                "type_name": types[slug]["display_name"],
                "classes": [c["ml_class"]["name"] for c in el["classifications"]],
                "name": el["name"],
                "page_id": page.get("id"),
                "page_name": page.get("name"),
                "folder": page.get("folder"),
                "image_width": zone["image"]["width"],
                "image_height": zone["image"]["height"],
                "polygon": zone["polygon"],
                "bbox": bbox(zone["polygon"]),
                "crop_url": zone["url"],
                "source": el["worker_run"]["summary"] if el["worker_run"] else "manuel",
                "confidence": el["confidence"],
                "created": el["created"],
            })

    counts = Counter(a["type"] for a in annotations)
    print(f"{len(annotations)} zones annotées :")
    for slug, n in counts.most_common():
        print(f"  {n:4d}  {slug} ({types[slug]['display_name']})")
    orphans = sum(a["page_id"] is None for a in annotations)
    if orphans:
        print(f"  {orphans} zones sans page retrouvée", file=sys.stderr)

    dest = out / "arkindex"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "pages.json").write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
    (dest / "annotations.json").write_text(json.dumps(annotations, ensure_ascii=False, indent=2), encoding="utf-8")
    flat = pd.DataFrame([
        {**{k: v for k, v in a.items() if k not in ("polygon", "bbox", "classes")},
         "classes": " | ".join(a["classes"]), **{f"bbox_{k}": v for k, v in a["bbox"].items()}}
        for a in annotations
    ])
    flat.to_csv(dest / "annotations.csv", index=False)
    print(f"-> {dest}/pages.json, annotations.json, annotations.csv")


def copy_metadata(data_dir: Path, out: Path) -> None:
    dest = out / "metadata"
    dest.mkdir(parents=True, exist_ok=True)
    sources = [data_dir / EMIGRES_OUT, data_dir / SURETE_OUT, *EXTRA_METADATA]
    for src in sources:
        if not src.exists():
            print(f"  absent (ignoré) : {src}", file=sys.stderr)
            continue
        shutil.copy2(src, dest / src.name)
        print(f"  copié : {src.name}")
    print(f"-> {dest}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", default=DEFAULT_CORPUS_ID, help="ID du corpus Arkindex (défaut : PictorIA)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="dossier de sortie (défaut : data/)")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR,
                        help="dossier des données, où se trouvent les JSON normalisés (défaut : PICTORIA_DATA_DIR)")
    parser.add_argument("--include-workers", action="store_true",
                        help="exporter aussi les zones produites par un worker (Kraken…)")
    parser.add_argument("--no-metadata-copy", action="store_true", help="ne pas copier les JSON de métadonnées")
    args = parser.parse_args()

    export_arkindex(get_client(), args.corpus, args.out, args.include_workers)
    if not args.no_metadata_copy:
        copy_metadata(args.data_dir, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
