"""Ajoute aux pages Arkindex les métadonnées des JSON normalisés, à partir du nom de l'image.

Chaque page du corpus porte le nom du fichier image importé (ex. `FRAN_0451_068594_L.jpg`).
Le script rattache chaque page à un dossier, puis crée les métadonnées de ce dossier et de
ses personnes sur l'élément `page`.

Prérequis : générer les JSON normalisés avec `scripts/normalize_metadata.py`
    02_Emigres_Revolution_française/2_emigres_normalized.json
    06_Fichier_Central_Surete/6_surete_normalized.json
(un objet par dossier, avec la liste `personnes`).

Rattachement : chaque dossier couvre la plage `premiere_image` .. `derniere_image` (incluses),
comparée sur le numéro de l'image dans sa série (`FRAN_0451_068594_L.jpg` -> `FRAN_0451_`, 68594).
Pour les émigrés, `derniere_image` est calculée par la normalisation (page qui précède le
dossier suivant).

Métadonnées : `page_dossier` (rang de la page dans son dossier, à partir de 1), celles du dossier
(dont la description complète et, pour la Sûreté, `date_debut` / `date_fin` en JJ/MM/AAAA),
puis, pour chaque personne et dans l'ordre du dossier : `personne` (forme standard, ex.
« GASTALDETTI (GOSTALDETTI), Eugène (01/01/1920 - 31/12/1921) ») et ses champs `nom`, `prenom`,
`variante_nom`, `variante_prenom`, `surnom`.

Utilisation :
    uv run python scripts/arkindex_metadata.py                   # simulation + rapport CSV
    uv run python scripts/arkindex_metadata.py --apply --limit 5 # essai sur 5 pages
    uv run python scripts/arkindex_metadata.py --apply --pages FRAN_0610_0000010_L.jpg
    uv run python scripts/arkindex_metadata.py --apply           # écrit dans Arkindex
    uv run python scripts/arkindex_metadata.py --apply --update  # supprime aussi les valeurs obsolètes

Idempotent : une métadonnée (même nom, même valeur) déjà présente n'est pas recréée.
"""

from __future__ import annotations

import argparse
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from arkindex_env import PROJECT_ROOT, get_client, get_worker_run_id
from normalize_metadata import (
    DEFAULT_DATA_DIR,
    EMIGRES_OUT,
    SURETE_OUT,
    local_image_names,
)
from normalize_metadata import load_dossiers as load_json

# Corpus « PictorIA » sur https://pictoria-doc.huma-num.fr
DEFAULT_CORPUS_ID = "6b9b394a-5909-4204-a02d-25d3c2f2b6e9"
DEFAULT_REPORT = PROJECT_ROOT / "outputs" / "arkindex_metadata_report.csv"

IMAGE_RE = re.compile(r"^(?P<prefix>.*_)(?P<num>\d+)(?:_L)?\.jpe?g$", re.IGNORECASE)

# (clé du dossier dans le JSON normalisé, nom de la métadonnée, type Arkindex)
EMIGRES_DOSSIER = [
    ("fonds", "fonds", "text"),
    ("departement", "departement", "text"),
    ("repertoire", "repertoire", "text"),
    ("cote", "cote", "text"),
    ("numero_dossier", "numero_dossier", "text"),
    ("description", "description", "text"),  # description complète d'origine
    ("url_slv", "url_slv", "url"),
    ("premiere_image", "premiere_image", "text"),
    ("derniere_image", "derniere_image", "text"),
    ("nbre_vues", "nbre_vues", "numeric"),
    ("nb_personnes", "nb_personnes", "numeric"),
]
SURETE_DOSSIER = [
    ("fonds", "fonds", "text"),
    ("repertoire", "repertoire", "text"),
    ("cote", "cote", "text"),
    ("numero_dossier", "numero_dossier", "text"),
    ("description", "description", "text"),  # description complète d'origine
    ("date", "date", "date"),  # « 1934-1939 » (intervalle indexé par Arkindex) ou « 1939 »
    ("date_debut", "date_debut", "text"),  # JJ/MM/AAAA : format non reconnu par le type `date`
    ("date_fin", "date_fin", "text"),
    ("premiere_image", "premiere_image", "text"),
    ("derniere_image", "derniere_image", "text"),
    ("nbre_vues", "nbre_vues", "numeric"),
    ("nb_personnes", "nb_personnes", "numeric"),
]
# Métadonnées envoyées pour chaque personne (clé JSON = nom de la métadonnée)
PERSONNE_FIELDS = ("personne", "nom", "prenom", "variante_nom", "variante_prenom", "surnom")
# Noms gérés par ce script (avec --update, leurs valeurs obsolètes sont supprimées),
# y compris ceux des versions précédentes (mention, particule).
MANAGED_NAMES = ({m for spec in (EMIGRES_DOSSIER, SURETE_DOSSIER) for _, m, _ in spec}
                 | set(PERSONNE_FIELDS) | {"page_dossier", "dossier", "mention", "particule"})


@dataclass
class Meta:
    name: str
    value: str | float
    type: str = "text"

    def as_api(self) -> dict:
        return {"type": self.type, "name": self.name, "value": self.value}

    def key(self) -> tuple[str, str]:
        return self.name, norm_value(self.value)


@dataclass
class Dossier:
    fonds: str
    repertoire: str
    label: str
    first: tuple[str, int]
    last: tuple[str, int]
    metadata: list[Meta] = field(default_factory=list)


# --------------------------------------------------------------------------- utilitaires


def parse_image(name) -> tuple[str, int] | None:
    m = IMAGE_RE.match(str(name).strip())
    return (m["prefix"], int(m["num"])) if m else None


def norm_value(value) -> str:
    """Représentation comparable : 5, 5.0 et '5' sont égaux."""
    try:
        f = float(value)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(value)


def to_meta(record: dict, spec) -> list[Meta]:
    out = []
    for key, name, mtype in spec:
        value = record.get(key)
        if value is None or str(value).strip() == "":
            continue
        out.append(Meta(name, float(value) if mtype == "numeric" else str(value).strip(), mtype))
    return out


def load_dossiers(json_path: Path, dossier_spec, warnings: list[str]) -> list[Dossier]:
    dossiers = []
    for rec in load_json(json_path):
        rec = dict(rec, nb_personnes=len(rec["personnes"]))
        if rec.get("date_debut") and rec.get("date_fin"):
            debut, fin = rec["date_debut"][-4:], rec["date_fin"][-4:]  # années (JJ/MM/AAAA)
            rec["date"] = debut if debut == fin else f"{debut}-{fin}"
        first, last = parse_image(rec.get("premiere_image", "")), parse_image(rec.get("derniere_image", ""))
        dossier = f" | {rec['dossier']}" if rec.get("dossier") else ""
        label = f"{rec['cote']}{dossier} — {' | '.join(p.get('nom', '?') for p in rec['personnes'])}"
        if first is None or last is None or first[0] != last[0]:
            if rec.get("premiere_image"):
                warnings.append(f"plage d'images inutilisable, dossier ignoré : {label}")
            continue
        meta = to_meta(rec, dossier_spec)
        for p in rec["personnes"]:
            meta += [Meta(k, p[k]) for k in PERSONNE_FIELDS if p.get(k)]
        # Arkindex refuse deux métadonnées identiques (même nom, même valeur) sur un élément :
        # ex. `nom=SABRAN` pour les 4 SABRAN d'un dossier. On garde la première occurrence.
        seen: set[tuple[str, str]] = set()
        meta = [m for m in meta if not (m.key() in seen or seen.add(m.key()))]
        dossiers.append(Dossier(rec["fonds"], rec["repertoire"], label, first, last, meta))
    return dossiers


def assign_pages(dossiers: list[Dossier], pages: dict) -> tuple[dict[str, Dossier], list[str]]:
    """{nom de page: dossier} ; signale les chevauchements de plages."""
    by_prefix: dict[str, list[Dossier]] = defaultdict(list)
    for d in dossiers:
        by_prefix[d.first[0]].append(d)
    for lst in by_prefix.values():
        lst.sort(key=lambda d: d.first[1])

    problems = []
    for lst in by_prefix.values():
        for a, b in pairwise(lst):
            if b.first[1] <= a.last[1]:
                problems.append(f"plages qui se chevauchent : {a.label} / {b.label}")

    mapping = {}
    starts = {p: [d.first[1] for d in lst] for p, lst in by_prefix.items()}
    for name in pages:
        parsed = parse_image(name)
        if not parsed or parsed[0] not in by_prefix:
            continue
        lst = by_prefix[parsed[0]]
        i = bisect_right(starts[parsed[0]], parsed[1]) - 1
        if i >= 0 and parsed[1] <= lst[i].last[1]:
            mapping[name] = lst[i]
    return mapping, problems


def page_ranks(mapping: dict[str, Dossier], local_names: set[str]) -> dict[str, int]:
    """Rang (1..n) de chaque page dans son dossier.

    La numérotation des images a des trous : on prend donc le rang, pas l'écart au numéro de la
    première image. On classe l'union des pages Arkindex et des images locales du dossier, pour
    qu'une page absente d'Arkindex ne décale pas les suivantes.
    """
    members: dict[int, set[str]] = defaultdict(set)
    by_id = {}
    for name, d in mapping.items():
        members[id(d)].add(name)
        by_id[id(d)] = d
    for name in local_names:
        parsed = parse_image(name)
        if not parsed:
            continue
        for key, d in by_id.items():
            if parsed[0] == d.first[0] and d.first[1] <= parsed[1] <= d.last[1]:
                members[key].add(name)
                break
    ranks = {}
    for names in members.values():
        for rank, name in enumerate(sorted(names, key=lambda n: parse_image(n)[1]), 1):
            ranks[name] = rank
    return ranks


# --------------------------------------------------------------------------- Arkindex


def fetch_pages(cli, corpus_id: str, element_type: str) -> dict[str, dict]:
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


def plan_element(element: dict, wanted: list[Meta]) -> tuple[list[Meta], list[dict]]:
    """(à créer, obsolètes) en comparant les couples (nom, valeur) à l'existant."""
    existing = list(element.get("metadata") or [])
    remaining = Counter((md["name"], norm_value(md["value"])) for md in existing)
    to_create = []
    for meta in wanted:
        if remaining[meta.key()] > 0:
            remaining[meta.key()] -= 1
        else:
            to_create.append(meta)
    obsolete = []
    for md in existing:
        k = (md["name"], norm_value(md["value"]))
        if md["name"] in MANAGED_NAMES and remaining[k] > 0:
            remaining[k] -= 1
            obsolete.append(md)
    return to_create, obsolete


def push_element(cli, worker_run_id: str, element_id: str, to_create, obsolete, update: bool) -> None:
    if update:
        for md in obsolete:
            cli.request("DestroyMetaData", id=md["id"])
    if to_create:
        cli.request(
            "CreateMetaDataBulk",
            id=element_id,
            body={"worker_run_id": worker_run_id, "metadata_list": [m.as_api() for m in to_create]},
        )


# --------------------------------------------------------------------------- main


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", default=DEFAULT_CORPUS_ID, help="ID du corpus Arkindex (défaut : PictorIA)")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="dossier contenant les CSV")
    parser.add_argument("--element-type", default="page", help="type d'élément portant le nom de l'image")
    parser.add_argument("--apply", action="store_true", help="écrire réellement dans Arkindex (sinon simulation)")
    parser.add_argument("--update", action="store_true", help="avec --apply : supprimer les valeurs obsolètes")
    parser.add_argument("--limit", type=int, help="ne traiter que les N premières pages (pour tester)")
    parser.add_argument("--pages", nargs="+", metavar="NOM", help="ne traiter que ces pages (noms d'image)")
    parser.add_argument("--workers", type=int, default=4, help="requêtes parallèles (défaut : 4)")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT, help="chemin du rapport CSV")
    args = parser.parse_args()

    for path in (args.data_dir / EMIGRES_OUT, args.data_dir / SURETE_OUT):
        if not path.exists():
            sys.exit(f"{path} introuvable : lancer d'abord scripts/normalize_metadata.py")

    warnings: list[str] = []
    dossiers = load_dossiers(args.data_dir / EMIGRES_OUT, EMIGRES_DOSSIER, warnings)
    dossiers += load_dossiers(args.data_dir / SURETE_OUT, SURETE_DOSSIER, warnings)

    cli = get_client()
    worker_run_id = get_worker_run_id()
    pages = fetch_pages(cli, args.corpus, args.element_type)
    print(f"{len(pages)} éléments « {args.element_type} » dans le corpus")

    mapping, problems = assign_pages(dossiers, pages)
    for w in warnings + problems:
        print("ATTENTION :", w, file=sys.stderr)

    ranks = page_ranks(mapping, local_image_names(args.data_dir))

    known_prefixes = {d.first[0] for d in mapping.values()}
    orphans = sorted(n for n in pages if n not in mapping and (p := parse_image(n)) and p[0] in known_prefixes)

    names = sorted(mapping)
    if args.pages:
        unknown = sorted(set(args.pages) - set(mapping))
        if unknown:
            print(f"ATTENTION : pages absentes ou non rattachées : {unknown}", file=sys.stderr)
        names = [n for n in names if n in set(args.pages)]
    if args.limit:
        names = names[: args.limit]
    rows, jobs = [], []
    for name in names:
        d, el = mapping[name], pages[name]
        wanted = [Meta("page_dossier", float(ranks[name]), "numeric"), *d.metadata]
        to_create, obsolete = plan_element(el, wanted)
        if to_create or (obsolete and args.update):
            status = "a_ecrire"
            jobs.append((len(rows), el["id"], to_create, obsolete))
        else:
            status = "a_jour" if not obsolete else "a_jour+obsoletes"
        rows.append({
            "page": name, "element_id": el["id"], "fonds": d.fonds, "repertoire": d.repertoire,
            "dossier": d.label, "page_dossier": ranks[name], "statut": status, "nb_a_creer": len(to_create),
            "a_creer": " ; ".join(f"{m.name}={m.value}" for m in to_create),
            "obsoletes": " ; ".join(f"{md['name']}={md['value']}" for md in obsolete),
        })
    rows += [{"page": n, "element_id": pages[n]["id"], "statut": "non_rattachee"} for n in orphans]

    if args.apply and jobs:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(push_element, cli, worker_run_id, eid, c, o, args.update): i
                       for i, eid, c, o in jobs}
            for fut in tqdm(as_completed(futures), total=len(futures), desc="Envoi des métadonnées", unit="page"):
                i = futures[fut]
                try:
                    fut.result()
                    rows[i]["statut"] = "ecrit"
                except Exception as e:  # noqa: BLE001 - on continue et on consigne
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
