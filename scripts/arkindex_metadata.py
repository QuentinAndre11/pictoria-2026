"""Ajoute aux pages Arkindex les métadonnées des CSV, en s'appuyant sur le nom de l'image.

Chaque page du corpus porte le nom du fichier image importé (ex. `FRAN_0451_068594_L.jpg`).
Le script rattache chaque page à une ligne de CSV, puis crée les métadonnées correspondantes
sur l'élément `page`.

Règles de rattachement (cf. CLAUDE.md) :
- Émigrés (`2_emigres.csv`) : une ligne par dossier, `image` = première page. Dans une même
  série (préfixe du nom), une page appartient au dernier dossier dont la première image est
  <= à elle. Les pages placées avant le premier dossier ne sont rattachées à rien.
- Sûreté (`Fichier_Central_Sureté_metadonnees.csv`) : chaque dossier couvre la plage
  `premiere_image` .. `derniere_image` (bornes incluses).

Les noms sont comparés sur leur numéro (`FRAN_0451_068594_L.jpg` -> série `FRAN_0451_`, n° 68594).
La liste des pages vient d'Arkindex : les images n'ont pas besoin d'être présentes en local,
seuls les CSV sont lus.

Utilisation :
    uv run python scripts/arkindex_metadata.py            # simulation + rapport CSV
    uv run python scripts/arkindex_metadata.py --apply    # écrit dans Arkindex
    uv run python scripts/arkindex_metadata.py --apply --update   # corrige aussi les valeurs différentes

Le script est idempotent : une métadonnée qui existe déjà avec le même nom n'est pas recréée.
"""

from __future__ import annotations

import argparse
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from arkindex_env import PROJECT_ROOT, get_client, get_worker_run_id

# Corpus « PictorIA » sur https://pictoria-doc.huma-num.fr
DEFAULT_CORPUS_ID = "6b9b394a-5909-4204-a02d-25d3c2f2b6e9"
DEFAULT_DATA_DIR = Path("/mnt/c/Users/quent/Desktop/hackhaton/data")
EMIGRES_CSV = Path("02_Emigres_Revolution_française") / "2_emigres.csv"
SURETE_CSV = Path("06_Fichier_Central_Surete") / "Fichier_Central_Sureté_metadonnees.csv"
DEFAULT_REPORT = PROJECT_ROOT / "outputs" / "arkindex_metadata_report.csv"

IMAGE_RE = re.compile(r"^(?P<prefix>.*_)(?P<num>\d+)(?:_L)?\.jpe?g$", re.IGNORECASE)


@dataclass
class Meta:
    name: str
    value: str | float
    type: str = "text"  # text, markdown, date, location, reference, numeric, url

    def as_api(self) -> dict:
        return {"type": self.type, "name": self.name, "value": self.value}


@dataclass
class Assignment:
    fonds: str
    repertoire: str
    description: str
    metadata: list[Meta] = field(default_factory=list)


# --------------------------------------------------------------------------- utilitaires


def parse_image(name: str) -> tuple[str, int] | None:
    """`FRAN_0451_068594_L.jpg` -> ('FRAN_0451_', 68594) ; None si le nom ne suit pas le motif."""
    m = IMAGE_RE.match(name.strip())
    return (m["prefix"], int(m["num"])) if m else None


def clean_image_name(raw) -> str:
    """Corrige les cellules abîmées, ex. `FRAN_0451_069546_L | http:.jpg`."""
    name = str(raw).split("|")[0].strip()
    if not name.lower().endswith((".jpg", ".jpeg")):
        name += ".jpg"
    return name


def clean_text(value) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = " ".join(str(value).split())  # normalise espaces insécables et retours à la ligne
    return text or None


def build_meta(row: pd.Series, spec: list[tuple[str, str, str]]) -> list[Meta]:
    """spec = [(colonne_csv, nom_metadonnee, type)] ; les cellules vides sont ignorées."""
    out = []
    for col, name, mtype in spec:
        value = clean_text(row.get(col))
        if value is None:
            continue
        if mtype == "numeric":
            try:
                value = float(value)
            except ValueError:
                mtype = "text"
        out.append(Meta(name, value, mtype))
    return out


# --------------------------------------------------------------------------- mappings


EMIGRES_SPEC = [
    ("repertoire", "repertoire", "text"),
    ("cote", "cote", "text"),
    ("description", "description", "text"),
    ("url_slv", "url_slv", "url"),
    ("image", "premiere_image", "text"),
]

SURETE_SPEC = [
    ("repertoire", "repertoire", "text"),
    ("cote", "cote", "text"),
    ("dossier", "dossier", "text"),
    ("description", "description", "text"),
    ("nbre_vues", "nbre_vues", "numeric"),
    ("premiere_image", "premiere_image", "text"),
    ("derniere_image", "derniere_image", "text"),
]


def map_emigres(csv_path: Path, pages: dict[str, int], warnings: list[str]) -> dict[str, Assignment]:
    """Un dossier va de son `image` jusqu'à la page qui précède le dossier suivant (même série)."""
    fonds = "Émigrés (Révolution française)"
    df = pd.read_csv(csv_path, dtype=str)
    df["image"] = df["image"].map(clean_image_name)

    by_prefix: dict[str, list[tuple[int, pd.Series]]] = defaultdict(list)
    for _, row in df.iterrows():
        parsed = parse_image(row["image"])
        if parsed is None:
            warnings.append(f"[émigrés] nom d'image illisible : {row['image']!r} ({row['cote']})")
            continue
        if row["image"] not in pages:
            warnings.append(
                f"[émigrés] première image absente d'Arkindex : {row['image']} ({row['cote']}) "
                "-> ce dossier ne reçoit aucune page"
            )
        by_prefix[parsed[0]].append((parsed[1], row))

    pages_by_prefix = _pages_by_prefix(pages)
    result: dict[str, Assignment] = {}
    for prefix, starts in by_prefix.items():
        starts.sort(key=lambda t: t[0])  # le CSV n'est pas toujours trié
        nums = [n for n, _ in starts]
        for num, page_name in pages_by_prefix.get(prefix, []):
            i = bisect_right(nums, num) - 1
            if i < 0:
                continue  # page avant le premier dossier
            row = starts[i][1]
            meta = [Meta("fonds", fonds)] + build_meta(row, EMIGRES_SPEC)
            result[page_name] = Assignment(fonds, row["repertoire"], clean_text(row["description"]) or "", meta)
    return result


def map_surete(csv_path: Path, pages: dict[str, int], warnings: list[str]) -> dict[str, Assignment]:
    """Chaque dossier couvre la plage premiere_image..derniere_image (incluses)."""
    fonds = "Fichier central de la Sûreté"
    df = pd.read_csv(csv_path, dtype=str).dropna(subset=["premiere_image", "derniere_image"])

    ranges: dict[str, list[tuple[int, int, pd.Series]]] = defaultdict(list)
    for _, row in df.iterrows():
        first, last = parse_image(row["premiere_image"]), parse_image(row["derniere_image"])
        if first is None or last is None or first[0] != last[0]:
            warnings.append(f"[sûreté] plage illisible pour {row['repertoire']}")
            continue
        ranges[first[0]].append((first[1], last[1], row))

    pages_by_prefix = _pages_by_prefix(pages)
    result: dict[str, Assignment] = {}
    for prefix, items in ranges.items():
        items.sort(key=lambda t: t[0])
        starts = [a for a, _, _ in items]
        for num, page_name in pages_by_prefix.get(prefix, []):
            i = bisect_right(starts, num) - 1
            if i < 0 or num > items[i][1]:
                continue  # hors de toute plage
            row = items[i][2]
            meta = [Meta("fonds", fonds)] + build_meta(row, SURETE_SPEC)
            result[page_name] = Assignment(fonds, row["repertoire"], clean_text(row["description"]) or "", meta)
    return result


def _pages_by_prefix(pages: dict) -> dict[str, list[tuple[int, str]]]:
    out: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for name in pages:
        parsed = parse_image(name)
        if parsed:
            out[parsed[0]].append((parsed[1], name))
    for lst in out.values():
        lst.sort()
    return out


# --------------------------------------------------------------------------- Arkindex


def fetch_pages(cli, corpus_id: str, element_type: str) -> dict[str, dict]:
    """{nom: élément} pour toutes les pages du corpus, avec leurs métadonnées existantes."""
    pages: dict[str, dict] = {}
    duplicates: Counter = Counter()
    it = cli.paginate("ListElements", corpus=corpus_id, type=element_type, with_metadata=True, page_size=500)
    for el in tqdm(it, desc="Lecture des pages Arkindex", unit="page"):
        if el["name"] in pages:
            duplicates[el["name"]] += 1
            continue
        pages[el["name"]] = el
    if duplicates:
        print(f"ATTENTION : {len(duplicates)} noms de page en double, seule la 1re occurrence est traitée "
              f"(ex. {list(duplicates)[:3]})", file=sys.stderr)
    return pages


def same_value(existing, wanted: Meta) -> bool:
    if wanted.type == "numeric":
        try:
            return float(existing) == float(wanted.value)
        except (TypeError, ValueError):
            return False
    return str(existing) == str(wanted.value)


def plan_element(element: dict, wanted: list[Meta]) -> tuple[list[Meta], list[tuple[dict, Meta]]]:
    """Renvoie (à créer, à mettre à jour) en comparant au contenu actuel de l'élément."""
    existing = {md["name"]: md for md in (element.get("metadata") or [])}
    to_create, to_update = [], []
    for meta in wanted:
        current = existing.get(meta.name)
        if current is None:
            to_create.append(meta)
        elif not same_value(current["value"], meta):
            to_update.append((current, meta))
    return to_create, to_update


def push_element(cli, worker_run_id: str, element_id: str, to_create, to_update, update: bool) -> None:
    if to_create:
        cli.request(
            "CreateMetaDataBulk",
            id=element_id,
            body={"worker_run_id": worker_run_id, "metadata_list": [m.as_api() for m in to_create]},
        )
    if update:
        for current, meta in to_update:
            cli.request("PartialUpdateMetaData", id=current["id"], body={"type": meta.type, "value": meta.value})


# --------------------------------------------------------------------------- main


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", default=DEFAULT_CORPUS_ID, help="ID du corpus Arkindex (défaut : PictorIA)")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="dossier contenant les CSV")
    parser.add_argument("--element-type", default="page", help="type d'élément portant le nom de l'image")
    parser.add_argument("--apply", action="store_true", help="écrire réellement dans Arkindex (sinon simulation)")
    parser.add_argument("--update", action="store_true", help="avec --apply : corriger les valeurs qui diffèrent")
    parser.add_argument("--limit", type=int, help="ne traiter que les N premières pages (pour tester)")
    parser.add_argument("--workers", type=int, default=4, help="requêtes parallèles (défaut : 4)")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT, help="chemin du rapport CSV")
    args = parser.parse_args()

    cli = get_client()
    worker_run_id = get_worker_run_id()

    pages = fetch_pages(cli, args.corpus, args.element_type)
    print(f"{len(pages)} éléments « {args.element_type} » dans le corpus")

    warnings: list[str] = []
    mapping: dict[str, Assignment] = {}
    mapping.update(map_emigres(args.data_dir / EMIGRES_CSV, pages, warnings))
    mapping.update(map_surete(args.data_dir / SURETE_CSV, pages, warnings))
    for w in warnings:
        print("ATTENTION :", w, file=sys.stderr)

    # Pages d'une série connue mais rattachées à aucun dossier : utile pour le contrôle
    known_prefixes = {parse_image(n)[0] for n in mapping}
    orphans = sorted(n for n in pages if n not in mapping and (p := parse_image(n)) and p[0] in known_prefixes)

    names = sorted(mapping)
    if args.limit:
        names = names[: args.limit]

    rows, jobs = [], []
    for name in names:
        a, el = mapping[name], pages[name]
        to_create, to_update = plan_element(el, a.metadata)
        status = "a_jour"
        if to_create:
            status = "a_creer"
        if to_update:
            status = "a_mettre_a_jour" if args.update else ("conflit" if not to_create else "a_creer+conflit")
        rows.append({
            "page": name, "element_id": el["id"], "fonds": a.fonds, "repertoire": a.repertoire,
            "description": a.description, "statut": status,
            "a_creer": ", ".join(m.name for m in to_create),
            "differences": "; ".join(f"{m.name}: {c['value']!r} -> {m.value!r}" for c, m in to_update),
        })
        if to_create or (to_update and args.update):
            jobs.append((len(rows) - 1, el["id"], to_create, to_update))
    rows += [{"page": n, "element_id": pages[n]["id"], "statut": "non_rattachee"} for n in orphans]

    if args.apply and jobs:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(push_element, cli, worker_run_id, eid, c, u, args.update): i for i, eid, c, u in jobs
            }
            for fut in tqdm(as_completed(futures), total=len(futures), desc="Envoi des métadonnées", unit="page"):
                i = futures[fut]
                try:
                    fut.result()
                    rows[i]["statut"] = "ecrit"
                except Exception as e:  # noqa: BLE001 - on veut continuer et tout consigner
                    rows[i]["statut"] = f"erreur: {e}"

    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = pd.DataFrame(rows)
    report.to_csv(args.report, index=False)

    print("\nRésumé :")
    print(report.groupby(["fonds", "statut"], dropna=False).size().to_string() if len(report) else "  rien")
    print(f"\nRapport : {args.report}")
    if not args.apply:
        print(f"Simulation : {len(jobs)} pages seraient modifiées. Relancer avec --apply pour écrire dans Arkindex.")
    return 1 if any(str(r.get("statut", "")).startswith("erreur") for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
