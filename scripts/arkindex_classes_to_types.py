"""Convertit les classes (MLClass) des zones annotées en types d'élément Arkindex.

Les zones dessinées pour entraîner YOLO ont toutes le type `image` et portent leur catégorie dans
une classification (ex. « Tampon date »). Or l'export pour la détection d'objets se base sur le
type d'élément : ce script donne à chaque zone le type correspondant à sa classe.

Le changement de type se fait en place (PATCH de l'élément) : l'identifiant, la zone, le parent
et les classifications sont conservés.

Correspondance classe -> type : `CLASS_TO_TYPE`. Les types qui existent déjà dans le corpus sont
réutilisés ; les autres sont créés (le nom affiché est celui de la classe).

Utilisation :
    uv run python scripts/arkindex_classes_to_types.py           # simulation
    uv run python scripts/arkindex_classes_to_types.py --apply   # écrit dans Arkindex
    uv run python scripts/arkindex_classes_to_types.py --apply --delete-empty-type empreinte
        # supprime aussi un type devenu inutile (refusé s'il porte encore des éléments)

Idempotent : une fois converties, les zones n'ont plus le type source et ne sont plus traitées.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from arkindex_env import get_client

DEFAULT_CORPUS_ID = "6b9b394a-5909-4204-a02d-25d3c2f2b6e9"  # PictorIA

# nom de la classe -> slug du type
CLASS_TO_TYPE = {
    "Empreintes digitales": "empreintes",  # existe déjà (« Empreintes »)
    "Photo identité": "photos",  # existe déjà (« Photo identité »)
    "Tampon date": "dates",  # existe déjà (« Tampon dates »)
    "Tampon Directeur général": "directeur",  # existe déjà (« Directeur »)
    "Timbre fiscal": "timbre",  # existe déjà (« Timbre fiscal »)
    # tous les tampons sont regroupés dans un seul type (cf. arkindex_merge_types.py), sauf les dates
    "Tampon Expulsé": "tampon",
    "Tampon Expulsion rectangle": "tampon",
    "Tampon fichier central": "tampon",
    "Tampon Fichier central rond": "tampon",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", default=DEFAULT_CORPUS_ID, help="ID du corpus Arkindex (défaut : PictorIA)")
    parser.add_argument("--source-type", default="image", help="type actuel des zones annotées (défaut : image)")
    parser.add_argument("--apply", action="store_true", help="écrire réellement dans Arkindex (sinon simulation)")
    parser.add_argument("--delete-empty-type", nargs="+", default=[], metavar="SLUG",
                        help="types à supprimer, seulement s'ils n'ont aucun élément")
    parser.add_argument("--workers", type=int, default=8, help="requêtes parallèles (défaut : 8)")
    args = parser.parse_args()

    cli = get_client()
    corpus_types = {t["slug"]: t for t in cli.request("RetrieveCorpus", id=args.corpus)["types"]}
    existing_types = set(corpus_types)

    # ListElements ne renvoie pas les classifications : il faut lire chaque élément.
    ids = [e["id"] for e in cli.paginate("ListElements", corpus=args.corpus, type=args.source_type, page_size=500)]
    with ThreadPoolExecutor(args.workers) as pool:
        elements = list(pool.map(lambda i: cli.request("RetrieveElement", id=i), ids))
    print(f"{len(elements)} éléments « {args.source_type} »")

    plan: list[tuple[dict, str]] = []
    skipped: Counter = Counter()
    for el in elements:
        names = {c["ml_class"]["name"] for c in el["classifications"]}
        if len(names) != 1:
            skipped["sans classe" if not names else "plusieurs classes"] += 1
            print(f"  ignoré ({len(names)} classes) : {el['id']} {sorted(names)}", file=sys.stderr)
            continue
        (name,) = names
        if name not in CLASS_TO_TYPE:
            skipped[f"classe sans type : {name}"] += 1
            continue
        plan.append((el, CLASS_TO_TYPE[name]))

    by_type = Counter(slug for _, slug in plan)
    to_create = sorted({slug for slug in by_type if slug not in existing_types})
    class_of = {v: k for k, v in CLASS_TO_TYPE.items()}
    class_of["tampon"] = "Tampon"  # type commun à plusieurs classes
    print("\nConversions prévues :")
    for slug, n in sorted(by_type.items()):
        flag = " (type à créer)" if slug in to_create else ""
        print(f"  {n:4d}  {class_of[slug]!r:32} -> {slug}{flag}")
    for reason, n in skipped.items():
        print(f"  {n:4d}  ignorés : {reason}")

    to_delete = []
    for slug in args.delete_empty_type:
        if slug not in corpus_types:
            print(f"  type {slug!r} absent du corpus", file=sys.stderr)
        elif slug in CLASS_TO_TYPE.values() or slug == args.source_type:
            sys.exit(f"Refus : le type {slug!r} est utilisé par la conversion")
        elif next(iter(cli.paginate("ListElements", corpus=args.corpus, type=slug, page_size=1)), None):
            print(f"  type {slug!r} non vide : conservé", file=sys.stderr)
        else:
            to_delete.append(corpus_types[slug])
            print(f"  type vide à supprimer : {slug}")

    if not args.apply:
        print(f"\nSimulation : {len(to_create)} types à créer, {len(to_delete)} à supprimer, "
              f"{len(plan)} éléments à convertir. "
              "Relancer avec --apply pour écrire dans Arkindex.")
        return 0

    for slug in to_create:
        cli.request("CreateElementType", body={
            "corpus": args.corpus, "slug": slug, "display_name": class_of[slug], "folder": False,
        })
        print(f"Type créé : {slug} ({class_of[slug]})")

    def convert(item):
        el, slug = item
        cli.request("PartialUpdateElement", id=el["id"], body={"type": slug})

    for t in to_delete:
        cli.request("DestroyElementType", id=t["id"])
        print(f"Type supprimé : {t['slug']} ({t['display_name']})")

    errors = 0
    with ThreadPoolExecutor(args.workers) as pool:
        for (el, slug), fut in zip(plan, [pool.submit(convert, it) for it in plan]):
            try:
                fut.result()
            except Exception as e:  # noqa: BLE001 - on continue et on signale
                errors += 1
                print(f"ERREUR {el['id']} -> {slug} : {e}", file=sys.stderr)
    print(f"\n{len(plan) - errors} éléments convertis, {errors} erreurs.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
