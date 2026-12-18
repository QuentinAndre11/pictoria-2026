"""Fusionne plusieurs types d'élément Arkindex en un seul.

Sont fusionnés les types dont le slug ou le nom affiché commence par `--prefix` (casse ignorée).
Leurs éléments prennent le type cible (créé s'il n'existe pas). Le changement se fait en place
(PATCH) : l'identifiant, la zone, le parent et les classifications sont conservés. La classe
d'origine (ex. « Tampon Expulsé ») reste donc lisible. Les types source, une fois vides, sont
supprimés.

Utilisation :
    uv run python scripts/arkindex_merge_types.py --prefix tampon --target tampon           # simulation
    uv run python scripts/arkindex_merge_types.py --prefix tampon --target tampon --apply   # écrit
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor

from arkindex_env import get_client

DEFAULT_CORPUS_ID = "6b9b394a-5909-4204-a02d-25d3c2f2b6e9"  # PictorIA


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", default=DEFAULT_CORPUS_ID, help="ID du corpus Arkindex (défaut : PictorIA)")
    parser.add_argument("--prefix", required=True, help="préfixe du slug ou du nom affiché des types à fusionner")
    parser.add_argument("--target", required=True, help="slug du type cible")
    parser.add_argument("--target-name", help="nom affiché du type cible s'il faut le créer (défaut : slug en capitale)")
    parser.add_argument("--exclude", nargs="+", default=[], metavar="SLUG", help="types à ne pas fusionner")
    parser.add_argument("--keep-types", action="store_true", help="ne pas supprimer les types source vidés")
    parser.add_argument("--apply", action="store_true", help="écrire réellement dans Arkindex (sinon simulation)")
    parser.add_argument("--workers", type=int, default=8, help="requêtes parallèles (défaut : 8)")
    args = parser.parse_args()

    cli = get_client()
    types = cli.request("RetrieveCorpus", id=args.corpus)["types"]
    prefix = args.prefix.lower()
    sources = [
        t for t in types
        if t["slug"] != args.target and t["slug"] not in args.exclude and not t["folder"]
        and (t["slug"].lower().startswith(prefix) or t["display_name"].lower().startswith(prefix))
    ]
    target_exists = any(t["slug"] == args.target for t in types)
    target_name = args.target_name or args.target.replace("_", " ").capitalize()

    plan: list[tuple[str, str]] = []
    print(f"Fusion vers {args.target!r}" + ("" if target_exists else f" (type à créer : « {target_name} »)"))
    for t in sources:
        ids = [e["id"] for e in cli.paginate("ListElements", corpus=args.corpus, type=t["slug"], page_size=500)]
        plan += [(i, t["slug"]) for i in ids]
        print(f"  {len(ids):4d}  {t['slug']:32} ({t['display_name']})")
    print(f"  {len(plan):4d}  au total")

    if not args.apply:
        print("\nSimulation. Relancer avec --apply pour écrire dans Arkindex.")
        return 0

    if not target_exists:
        cli.request("CreateElementType", body={
            "corpus": args.corpus, "slug": args.target, "display_name": target_name, "folder": False,
        })
        print(f"Type créé : {args.target} ({target_name})")

    errors = 0
    with ThreadPoolExecutor(args.workers) as pool:
        futures = [pool.submit(cli.request, "PartialUpdateElement", id=i, body={"type": args.target}) for i, _ in plan]
        for (i, slug), fut in zip(plan, futures):
            try:
                fut.result()
            except Exception as e:  # noqa: BLE001 - on continue et on signale
                errors += 1
                print(f"ERREUR {i} ({slug}) : {e}", file=sys.stderr)
    print(f"{len(plan) - errors} éléments déplacés, {errors} erreurs.")

    if not args.keep_types:
        for t in sources:
            if next(iter(cli.paginate("ListElements", corpus=args.corpus, type=t["slug"], page_size=1)), None):
                print(f"  type {t['slug']!r} non vide : conservé", file=sys.stderr)
                continue
            cli.request("DestroyElementType", id=t["id"])
            print(f"Type supprimé : {t['slug']} ({t['display_name']})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
