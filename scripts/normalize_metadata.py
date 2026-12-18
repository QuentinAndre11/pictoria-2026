"""Normalise les CSV de métadonnées en JSON : un objet par dossier, avec la liste des personnes.

Entrées (dans le dossier de données) :
    02_Emigres_Revolution_française/2_emigres.csv
    06_Fichier_Central_Surete/Fichier_Central_Sureté_metadonnees.csv
Sorties (à côté des originaux, donc hors du dépôt) :
    02_Emigres_Revolution_française/2_emigres_normalized.json
    06_Fichier_Central_Surete/6_surete_normalized.json

Chaque fichier est une liste de dossiers :
    {"cote": ..., "description": ..., "premiere_image": ..., "derniere_image": ..., "nbre_vues": ...,
     "personnes": [{"personne": "SABRAN, Jules César", "nom": "SABRAN", "prenom": "Jules César"}, ...],
     "anomalies": [...]}
Champs d'une personne (les vides sont omis) : `personne` (forme standard, cf. `personne_label`),
`nom` (capitales), `prenom`, `variante_nom`, `variante_prenom`, `surnom`, `particule`,
`date_debut`, `date_fin` (Sûreté) ; `mention` (émigrés : épouse, veuve, née).
Les dates sont au format JJ/MM/AAAA. La source ne donne que des années : le début devient
le 01/01 et la fin le 31/12 de l'année.

Fonctions principales pour une personne de la Sûreté :
    normalize_personne_surete(texte, date_debut, date_fin) -> champs normalisés
    personne_json(champs) -> entrée JSON, avec la forme standard dans `personne`

Utilisation :
    uv run python scripts/normalize_metadata.py [--data-dir DOSSIER]
(par défaut, DOSSIER = variable PICTORIA_DATA_DIR, définie dans le shell ou dans `.env`)
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

# Dossier des données : variable PICTORIA_DATA_DIR (shell ou `.env` à la racine du dépôt),
# sinon le chemin de la machine d'origine.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
DEFAULT_DATA_DIR = Path(os.environ.get("PICTORIA_DATA_DIR", "/mnt/c/Users/quent/Desktop/hackhaton/data"))
EMIGRES_DIR = Path("02_Emigres_Revolution_française")
SURETE_DIR = Path("06_Fichier_Central_Surete")
EMIGRES_CSV = EMIGRES_DIR / "2_emigres.csv"
SURETE_CSV = SURETE_DIR / "Fichier_Central_Sureté_metadonnees.csv"
EMIGRES_OUT = EMIGRES_DIR / "2_emigres_normalized.json"
SURETE_OUT = SURETE_DIR / "6_surete_normalized.json"

DEPARTEMENTS = {"F_7_4954_3_BouchesduRhone": "Bouches-du-Rhône", "F_7_5618_Seine": "Seine"}

# Constats faits à la main sur les images (planches-contact des pages de début de dossier).
NOTES_MANUELLES = {
    "FRAN_0451_068731_L.jpg": "première page qui n'est pas une page de garde (lettre) : "
    "liasse sans numéro, rattachement à vérifier",
    "FRAN_F_7_5618_0979.jpg": "numéro de dossier hors séquence, mais la page de garde CHALIGNY "
    "(n° 35403) est bien à cette image : rattachement correct",
}

IMAGE_RE = re.compile(r"^(?P<prefix>.*_)(?P<num>\d+)(?:_L)?\.jpe?g$", re.IGNORECASE)


def ws(value) -> str | None:
    """Normalise les espaces (dont insécables) ; None si vide."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = " ".join(str(value).split())
    return text or None


def compact(d: dict) -> dict:
    """Retire les champs vides (None, NaN, chaîne vide), garde les listes."""
    return {k: v for k, v in d.items()
            if isinstance(v, list) or not (v is None or (isinstance(v, float) and pd.isna(v)) or v == "")}


def annee_vers_date(annee, fin: bool = False) -> str | None:
    """1934 -> « 01/01/1934 » (début) ou « 31/12/1934 » (fin)."""
    if annee is None or (isinstance(annee, float) and pd.isna(annee)):
        return None
    return f"{'31/12' if fin else '01/01'}/{int(annee):04d}"


def personne_label(p: dict) -> str:
    """Forme standard d'une personne ; les parties entre parenthèses absentes sont omises.

    NOM (PARTICULE) (VARIANTE_NOM), prénoms (variante_prenom) (dit surnom) (date_debut - date_fin)
    ex. « GASTALDETTI (GOSTALDETTI), Eugène », « GABBA, Piétro (dit Périno) (01/01/1920 - 31/12/1921) »
    """
    label = p.get("nom", "")
    for key in ("particule", "variante_nom"):
        if p.get(key):
            label += f" ({p[key].replace(' | ', ' / ')})"
    if p.get("prenom"):
        label += f", {p['prenom']}"
    if p.get("variante_prenom"):
        label += f" ({p['variante_prenom'].replace(' | ', ' / ')})"
    if p.get("surnom"):
        label += f" (dit {p['surnom'].replace(' | ', ' / ')})"
    if p.get("date_debut") or p.get("date_fin"):
        label += f" ({p.get('date_debut', '?')} - {p.get('date_fin', '?')})"
    return label


PERSONNE_KEYS = ("personne", "nom", "prenom", "particule", "variante_nom", "variante_prenom",
                 "surnom", "mention", "date_debut", "date_fin")


def personne_json(champs: dict) -> dict:
    """Entrée JSON d'une personne à partir de ses champs normalisés : ordre fixe, vides omis,
    et forme standard dans `personne`."""
    p = compact(champs)
    p["personne"] = personne_label(p)
    return {k: p[k] for k in PERSONNE_KEYS if k in p}


def load_dossiers(path: Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def personnes_df(dossiers: list[dict]) -> pd.DataFrame:
    """Vue à plat (une ligne par personne) pour l'analyse."""
    rows = []
    for d in dossiers:
        base = {k: v for k, v in d.items() if k not in ("personnes", "anomalies")}
        base["anomalies"] = " ; ".join(d.get("anomalies", []))
        base["nb_personnes"] = len(d["personnes"])
        for rang, p in enumerate(d["personnes"], 1):
            rows.append({**base, "personne_rang": rang, **p})
    return pd.DataFrame(rows)


def clean_image_name(raw) -> str:
    name = str(raw).split("|")[0].strip()
    return name if name.lower().endswith((".jpg", ".jpeg")) else name + ".jpg"


def list_images(folder: Path) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(".jpg"))


def local_image_names(data_dir: Path) -> set[str]:
    """Noms de toutes les images locales des deux fonds (sans les chemins)."""
    names: set[str] = set()
    for fonds in (EMIGRES_DIR, SURETE_DIR):
        for _, _, files in os.walk(data_dir / fonds):
            names.update(f for f in files if f.lower().endswith(".jpg"))
    return names


# =========================================================================== Émigrés

EMIGRE_LIEN_RE = re.compile(r"\((épouse|veuve|née)\s+([^)]*)\)\s*$", re.IGNORECASE)


def parse_emigre(person: str) -> dict:
    """`ROUX dit LAFARE, Louis Marie (épouse X)` -> nom, prenom, surnom, mention."""
    p = ws(person) or ""
    mention = None
    m = EMIGRE_LIEN_RE.search(p)
    if m:
        mention = f"{m[1].lower()} {m[2].strip()}"
        p = p[: m.start()].strip()
    nom, _, prenom = p.partition(",")
    nom, prenom, surnom = nom.strip(), ws(prenom), None
    m = re.match(r"^(.*?)\s+dit\s+(.+)$", nom, re.IGNORECASE)
    if m:
        nom, surnom = m[1].strip(), m[2].strip()
    return compact({"nom": nom.upper(), "prenom": prenom, "surnom": surnom, "mention": mention})


def normalize_emigres(data_dir: Path) -> list[dict]:
    df = pd.read_csv(data_dir / EMIGRES_CSV, dtype=str)
    df["image_brute"] = df["image"]
    df["image"] = df["image"].map(clean_image_name)
    df["numero_dossier"] = df["cote"].str.extract(r"Dossier\s+(\d+)")[0]
    df["article"] = df["cote"].str.split("|").str[0].str.strip()
    numeros = Counter(df["numero_dossier"].dropna())

    dossiers = []
    for rep, g in df.groupby("repertoire", sort=False):
        files = list_images(data_dir / EMIGRES_DIR / rep)
        g = g.assign(_present=g["image"].isin(files)).sort_values("image")
        present = g[g["_present"]]
        starts = [files.index(i) for i in present["image"]] + [len(files)]
        fins = {img: (files[b - 1], b - a) for img, a, b in zip(present["image"], starts, starts[1:])}
        prev_num = None
        for _, r in g.iterrows():
            notes = []
            if r["image"] != r["image_brute"]:
                notes.append(f"nom d'image corrigé (« {r['image_brute']} »)")
            if not r["_present"]:
                notes.append("première image absente du répertoire : aucune page rattachée")
            if pd.isna(r["numero_dossier"]):
                notes.append("numéro de dossier manquant dans la cote")
            elif numeros[r["numero_dossier"]] > 1:
                notes.append(f"numéro de dossier {r['numero_dossier']} en double")
            if r["_present"] and pd.notna(r["numero_dossier"]):
                n = int(r["numero_dossier"])
                if prev_num is not None and n < prev_num:
                    notes.append("numéro de dossier hors séquence par rapport à l'ordre des images")
                prev_num = n
            if r["image"] in NOTES_MANUELLES:
                notes.append(NOTES_MANUELLES[r["image"]])
            derniere, nb = fins.get(r["image"], (None, None))
            dossiers.append(compact({
                "fonds": "Émigrés (Révolution française)",
                "repertoire": rep,
                "departement": DEPARTEMENTS.get(rep),
                "cote": ws(r["cote"]),
                "article": r["article"],
                "numero_dossier": r["numero_dossier"],
                "description": ws(r["description"]),
                "url_slv": ws(r["url_slv"]),
                "premiere_image": r["image"],
                "derniere_image": derniere,
                "nbre_vues": nb,
                "personnes": [personne_json(parse_emigre(p)) for p in str(r["description"]).split("|") if p.strip()],
                "anomalies": notes,
            }))
    return dossiers


# =========================================================================== Sûreté

SURETE_RE = re.compile(r"^Fichier central de la Sûreté\. Dossier (?P<num>\S+) - (?P<body>.+?) \((?P<dates>[^()]*)\)$")
SURETE_REPEAT_RE = re.compile(r"\s*\([^()]*\)\s+et\s+Fichier central de la Sûreté\. Dossier \S+ - ")
UPPER_WORD_RE = re.compile(r"^[A-ZÀ-ÖØ-ÞŒҪ][A-ZÀ-ÖØ-ÞŒҪ'’\-]+$")
PARTICULES = {"DE", "D'", "DU", "DES", "VON", "VAN", "DI", "DA", "LA", "LE"}


def _is_nom_token(tok: str) -> bool:
    return bool(UPPER_WORD_RE.match(tok)) or tok in {"Y", "y"}


def normalize_personne_surete(person: str, date_debut: str | None = None, date_fin: str | None = None) -> dict:
    """Découpe une personne de la Sûreté en champs normalisés.

    `GABAI (DE) Isidore`, `GAST Gilberte Dite Fleur De Mai`, `GABBA Piétro "Périno"`… ;
    les dates (JJ/MM/AAAA) sont celles du dossier.
    """
    surnoms = re.findall(r'"([^"]+)"', person)
    p = re.sub(r'"[^"]+"', " ", person)
    p = re.sub(r"(\S)([(\[])", r"\1 \2", p)  # « GANNE(VIGIER) » -> « GANNE (VIGIER) »
    tokens = re.findall(r"\([^)]*\)|\[[^\]]*\]|\S+", p)

    nom, prenom, var_nom, var_prenom, particule = [], [], [], [], []
    state = "nom"
    for i, tok in enumerate(tokens):
        if tok.lower() in {"dit", "dite"}:  # tout ce qui suit est un surnom
            rest = tokens[i + 1 :]
            if state == "nom":  # « GARCIA DIT GALAND Joaquin » : surnom en capitales puis prénom
                k = 0
                while k < len(rest) and _is_nom_token(rest[k]):
                    k += 1
                surnoms.append(" ".join(rest[:k]))
                prenom += [t for t in rest[k:] if not t.startswith("(")]
            else:
                surnoms.append(" ".join(rest))
            break
        if tok[0] in "([":
            inner = re.sub(r"^OU\s+", "", tok[1:-1].strip(), flags=re.IGNORECASE)
            if not inner or inner == "-":
                continue
            if inner.upper() in PARTICULES:
                particule.append(inner.upper())
            elif inner == inner.upper():
                var_nom.append(inner)
            else:
                var_prenom.append(inner)
                state = "prenom"
            continue
        if state == "nom" and _is_nom_token(tok):
            nom.append(tok)
        else:
            state = "prenom"
            prenom.append(tok)

    if not prenom and len(var_prenom) == 1:  # « GALLAND (Louis) » : seul prénom connu
        prenom, var_prenom = var_prenom, []

    return compact({
        "nom": " ".join(nom).upper() or None,
        "prenom": " ".join(prenom) or None,
        "particule": " ".join(particule) or None,
        "variante_nom": " | ".join(var_nom) or None,
        "variante_prenom": " | ".join(var_prenom) or None,
        "surnom": " | ".join(s for s in surnoms if s) or None,
        "date_debut": date_debut,
        "date_fin": date_fin,
    })


def normalize_surete(data_dir: Path) -> list[dict]:
    df = pd.read_csv(data_dir / SURETE_CSV, dtype=str)
    dossiers = []
    for _, r in df.iterrows():
        desc = ws(r["description"]) or ""
        notes = []
        if SURETE_REPEAT_RE.search(desc):
            notes.append("description contenant plusieurs notices concaténées")
            desc = SURETE_REPEAT_RE.sub(" et ", desc)
        m = SURETE_RE.match(desc)
        if m is None:
            notes.append("description illisible")
            body, dates = desc, ""
        else:
            body, dates = m["body"], m["dates"]
        dm = re.fullmatch(r"\s*(\d{4})\s*-\s*(\d{4})\s*", dates)
        date_debut, date_fin = (annee_vers_date(dm[1]), annee_vers_date(dm[2], fin=True)) if dm else (None, None)
        if dm is None:
            notes.append("dates manquantes")
        if pd.isna(r["premiere_image"]):
            notes.append("aucune image indiquée")
        nums = re.findall(r"Dossier\s+([^\s|]+)", str(r["dossier"]))
        if len(nums) > 1:
            notes.append(f"plusieurs dossiers regroupés sur une ligne ({', '.join(nums)})")
        versement, _, article = str(r["cote"]).partition("/")

        persons, seen = [], set()
        for p in re.split(r"\s+et\s+", body):
            p = p.strip()
            if p and p not in seen:
                seen.add(p)
                persons.append(p)
        dossiers.append(compact({
            "fonds": "Fichier central de la Sûreté",
            "repertoire": r["repertoire"],
            "cote": r["cote"],
            "versement": versement,
            "article": article,
            "dossier": r["dossier"],
            "numero_dossier": " | ".join(nums) or None,
            "description": ws(r["description"]),
            "date_debut": date_debut,
            "date_fin": date_fin,
            "premiere_image": r["premiere_image"],
            "derniere_image": r["derniere_image"],
            "nbre_vues": int(r["nbre_vues"]) if pd.notna(r["nbre_vues"]) else None,
            "personnes": [personne_json(normalize_personne_surete(p, date_debut, date_fin)) for p in persons],
            "anomalies": notes,
        }))
    return dossiers


# =========================================================================== main


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args()

    for name, func, out in (("Émigrés", normalize_emigres, EMIGRES_OUT), ("Sûreté", normalize_surete, SURETE_OUT)):
        dossiers = func(args.data_dir)
        (args.data_dir / out).write_text(json.dumps(dossiers, ensure_ascii=False, indent=2), encoding="utf-8")
        n_pers = sum(len(d["personnes"]) for d in dossiers)
        print(f"{name} : {n_pers} personnes, {len(dossiers)} dossiers -> {args.data_dir / out}")
        for d in dossiers:
            if d["anomalies"]:
                print(f"   ! {d['cote']} — {d['description'][:60]} : {' ; '.join(d['anomalies'])}")


if __name__ == "__main__":
    main()
