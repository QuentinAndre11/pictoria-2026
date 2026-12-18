"""Aligne les personnes extraites par LLM sur les émigrés attendus, puis enrichit chaque dossier.

Entrées :
    RESULTATS/resume.csv     une ligne par personne extraite (sortie de l'extraction par LLM)
    RESULTATS/pages.csv      une ligne par page
    2_emigres_normalized.json  sortie de scripts/normalize_metadata.py (défaut : dans
                               PICTORIA_DATA_DIR/02_Emigres_Revolution_française, ou --meta)
Sorties (dans RESULTATS) :
    resume_aligne.csv        resume.csv + nom, prénom et mention corrigés
    2_emigres_enrichi.json   un objet par dossier, avec la clé `enrichissement`

Utilisation :
    uv sync --extra ner_emigres
    uv run python scripts/enrichir_metadata.py RESULTATS
(RESULTATS = dossier écrit par scripts/ner_extraction_emigres.py)
"""

import argparse
import csv
import json
import os
import re
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from rapidfuzz import fuzz
from unidecode import unidecode

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)
DATA_DIR = Path(os.environ.get("PICTORIA_DATA_DIR", "/mnt/c/Users/quent/Desktop/hackhaton/data"))
DEFAULT_META = DATA_DIR / "02_Emigres_Revolution_française" / "2_emigres_normalized.json"

SEUIL = 75
"""Score rapidfuzz minimal (0-100) pour accepter une correspondance floue."""

SEUIL_A_VERIFIER = 70
"""En dessous de ce score, un nom aligné est signalé dans ``a_verifier``."""

TYPES = {"couverture": "Couverture", "petition": "Pétition", "certificat": "Certificat",
         "deliberation": "Délibération", "arrete": "Arrêté", "acte_etat_civil": "État civil",
         "acte_notarie": "Acte notarié", "correspondance": "Correspondance", "liste": "Liste", "autre": "Autre"}
"""Libellé lisible de chaque ``type_page`` produit par l'extraction."""

FAMILLE = ("épou", "veuv", "femme", "mari", "fils", "fille", "père", "mère", "frère", "sœur",
           "neveu", "nièce", "cousin", "oncle", "tante", "née")
"""Mots de la mention qui désignent un membre de la famille ou un proche."""


# ---------------------------------------------------------------- utilitaires

def num_image(nom: str) -> int:
    """Numéro d'une image à partir de son nom : « FRAN_0451_068606_L.md » -> 68606."""
    return int(re.search(r"(\d+)(?:_L)?(?:\.\w+)?$", nom).group(1))


def trouver_dossier(fichier: str, meta: list[dict]) -> dict | None:
    """Dossier dont la plage d'images contient ``fichier``, ou None.

    Les dossiers sans ``derniere_image`` sont ignorés (plage inconnue).
    """
    n = num_image(Path(fichier).stem)
    return next((d for d in meta if d.get("derniere_image")
                 and num_image(d["premiere_image"]) <= n <= num_image(d["derniere_image"])), None)


def dans_dossier(d: dict, fichier: str) -> bool:
    """True si ``fichier`` appartient au dossier ``d``.

    Contrairement à :func:`trouver_dossier`, un dossier sans ``derniere_image`` est réduit à
    sa première image.
    """
    a = num_image(d["premiere_image"])
    b = num_image(d["derniere_image"]) if d.get("derniere_image") else a
    return a <= num_image(fichier) <= b


def nom_image(fichier: str) -> str:
    """Nom de l'image sans extension : « FRAN_0451_068606_L.md » -> « FRAN_0451_068606_L »."""
    return Path(fichier).stem


def norm(s: str | None) -> str:
    """Forme de comparaison d'un nom : sans accents, en minuscules, sans espaces autour."""
    return unidecode(s or "").lower().strip()


def vide_a_none(x):
    """Les cellules CSV vides ou « None » deviennent None."""
    return None if x in ("", "None", None) else x


def par_frequence(valeurs) -> list:
    """Valeurs non vides, sans doublon, de la plus fréquente à la moins fréquente."""
    return [x for x, _ in Counter(x for x in valeurs if x).most_common()]


def plus_frequent(valeurs):
    """Valeur non vide la plus fréquente, ou None."""
    return (par_frequence(valeurs) or [None])[0]


def lieux_de(ligne: dict) -> list[str]:
    """Lieux d'une ligne de resume.csv (stockés sous la forme « A; B »)."""
    return [x for x in ligne["lieux"].split("; ") if x]


def lire_csv(chemin: Path) -> list[dict]:
    """Lit un CSV UTF-8 en liste de dicts."""
    with open(chemin, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def ecrire_csv(chemin: Path, lignes: list[dict]) -> None:
    """Écrit un CSV UTF-8 ; l'en-tête est l'union ordonnée des clés des lignes."""
    colonnes = list(dict.fromkeys(k for ligne in lignes for k in ligne))
    with open(chemin, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=colonnes)
        w.writeheader()
        w.writerows(lignes)


# ---------------------------------------------------------------- 1. alignement

def aligner_personne(l: dict, meta: list[dict]) -> dict:
    """Ajoute à une ligne de resume.csv sa correspondance avec les émigrés attendus.

    methode = metadata_unique (personne émigrée, un seul émigré attendu), metadata_fuzzy
    (score >= SEUIL) ou aucune (on garde la forme lue).
    """
    d = trouver_dossier(l["fichier"], meta)
    cands = d["personnes"] if d else []
    # score de chaque émigré attendu : nom + prénom, et surnom + prénom s'il y en a un
    lu = norm(f"{l['nom']} {l['prenom']}")
    scores = [(max(fuzz.token_sort_ratio(lu, norm(f"{v} {p.get('prenom') or ''}"))
                   for v in filter(None, [p["nom"], p.get("surnom")])), p) for p in cands]
    score, best = max(scores, key=lambda x: x[0], default=(0, None))

    if l["est_emigre"] == "True" and len(cands) == 1:
        best, methode = cands[0], "metadata_unique"
    elif best and score >= SEUIL:
        methode = "metadata_fuzzy"
    else:
        best, methode = None, "aucune"

    l.update({"score_meta": round(score), "methode": methode,
              "nom_corrige": best["nom"] if best else l["nom"],
              "prenom_corrige": (best.get("prenom") or l["prenom"]) if best else l["prenom"],
              "mention_corrigee": (best.get("mention") or l["mention"]) if best else l["mention"]})
    return l


def aligner(resultats: Path, meta: list[dict]) -> None:
    """Lit ``resume.csv``, aligne chaque personne et écrit ``resume_aligne.csv``."""
    lignes = [aligner_personne(l, meta) for l in lire_csv(resultats / "resume.csv")]
    ecrire_csv(resultats / "resume_aligne.csv", lignes)
    n = {m: sum(l["methode"] == m for l in lignes) for m in ("metadata_unique", "metadata_fuzzy", "aucune")}
    print(f"{len(lignes)} personnes -> {resultats / 'resume_aligne.csv'} | {n}")


# ---------------------------------------------------------------- 2. enrichissement

def personne_page(l: dict) -> dict:
    """Une personne telle qu'extraite sur une image (avec la forme lue si elle a été corrigée)."""
    p = {"nom": l["nom_corrige"], "prenom": vide_a_none(l["prenom_corrige"]),
         "mention": vide_a_none(l["mention_corrigee"]),
         "est_emigre": l["est_emigre"] == "True", "sexe": vide_a_none(l["sexe"]),
         "age": int(l["age"]) if vide_a_none(l["age"]) else None,
         "date_naissance": vide_a_none(l["date_naissance"]),
         "profession": vide_a_none(l["profession"]), "etat_civil": vide_a_none(l["etat_civil"]),
         "lieux": lieux_de(l),
         "correction": {"methode": l["methode"], "score": int(l["score_meta"])}}
    if l["nom"] != l["nom_corrige"] or l["prenom"] != l["prenom_corrige"]:
        p["nom_lu"] = f"{l['nom']} {l['prenom']}".strip()   # forme lue par la HTR
    return p


def regrouper(lignes: list[dict]) -> list[dict]:
    """Fusionne les occurrences d'une même personne (nom + prénom corrigés) sur plusieurs images."""
    out = {}
    for l in lignes:
        k = (l["nom_corrige"].lower(), (l["prenom_corrige"] or "").lower())
        e = out.setdefault(k, {"nom": l["nom_corrige"], "prenom": vide_a_none(l["prenom_corrige"]),
                               "mention": vide_a_none(l["mention_corrigee"]),
                               "professions": [], "lieux": [], "images": []})
        e["professions"] += [l["profession"]] if vide_a_none(l["profession"]) else []
        e["lieux"] += lieux_de(l)
        e["images"].append(nom_image(l["fichier"]))
    for e in out.values():
        e["professions"] = par_frequence(e["professions"])
        e["lieux"] = par_frequence(e["lieux"])
        e["images"] = list(dict.fromkeys(e["images"]))
    return list(out.values())


def est_famille(l: dict) -> bool:
    """True si la mention lue désigne un membre de la famille ou un proche."""
    return any(k in (l["mention"] or "").lower() for k in FAMILLE)


def enrichir_dossier(d: dict, pages: list[dict], lignes: list[dict], source: dict) -> dict:
    """Renvoie une copie du dossier ``d`` enrichie par l'extraction (l'original reste intact).

    ``pages`` et ``lignes`` sont pages.csv et resume_aligne.csv ; ``source`` décrit la
    transcription et le modèle utilisés.
    """
    nd = json.loads(json.dumps(d))
    pg = [p for p in pages if dans_dossier(d, p["fichier"])]
    ls = [l for l in lignes if dans_dossier(d, l["fichier"])]

    # 1. extraction rattachée à chaque émigré attendu (dans sa propre fiche)
    emig = []
    for p in nd["personnes"]:
        g = [l for l in ls if l["methode"] != "aucune" and l["nom_corrige"] == p["nom"]
             and (p.get("prenom") or l["prenom"]) == l["prenom_corrige"]]
        emig += g
        p["extrait"] = {
            "sexe": plus_frequent(l["sexe"] for l in g),
            "age": plus_frequent(l["age"] for l in g),
            "date_naissance": plus_frequent(l["date_naissance"] for l in g),
            "etat_civil": plus_frequent(l["etat_civil"] for l in g),
            "mention": plus_frequent(l["mention"] for l in g),
            "professions": par_frequence(l["profession"] for l in g),
            "lieux": par_frequence(x for l in g for x in lieux_de(l)),
            "formes_lues": par_frequence(f"{l['nom']} {l['prenom']}".strip() for l in g),
            "images_sources": list(dict.fromkeys(nom_image(l["fichier"]) for l in g)),
            "conflits": [k for k in ("sexe", "date_naissance") if len(par_frequence(l[k] for l in g)) > 1]}
    autres = [l for l in ls if l not in emig]

    # 2. contrôle
    verif = []
    if pg and not emig:
        verif.append("émigré non retrouvé dans les pages")
    verif += [f"{nom_image(p['fichier'])}: {p['statut']}" for p in pg if p["statut"] in ("erreur", "degenere")]
    verif += [f"« {l['nom']} » lu pour {l['nom_corrige']} (score {l['score_meta']})"
              for l in emig if int(l["score_meta"]) < SEUIL_A_VERIFIER]
    verif += [f"{p['nom']}: {c} contradictoire" for p in nd["personnes"] for c in p["extrait"]["conflits"]]

    # 3. ajouts au niveau du dossier, sous une seule clé
    nd["enrichissement"] = {
        "source": source,
        "images_transcrites": len(pg),
        "images_exploitables": sum(p["statut"] == "ok" for p in pg),
        "composition": dict(Counter(TYPES.get(p.get("type_page"), "Autre") for p in pg if p["statut"] == "ok")),
        "indices_decision": list(dict.fromkeys(p["sujet"] for p in pg
                                 if p.get("type_page") in ("arrete", "deliberation")
                                 and re.search(r"radi|ray|maint", p.get("sujet") or "", re.I))),
        "pieces": [{"image": nom_image(p["fichier"]), "type": TYPES.get(p.get("type_page")),
                    "statut": p["statut"], "resume": vide_a_none(p.get("sujet")),
                    "personnes": [personne_page(l) for l in ls if l["fichier"] == p["fichier"]]}
                   for p in pg],
        "famille_et_proches": regrouper([l for l in autres if est_famille(l)]),
        "autres_personnes": regrouper([l for l in autres if not est_famille(l)]),
        "lieux": par_frequence(x for l in ls for x in lieux_de(l)),
        "a_verifier": list(dict.fromkeys(verif))}
    return nd


def enrichir(resultats: Path, meta: list[dict]) -> None:
    """Lit pages.csv et resume_aligne.csv, enrichit chaque dossier et écrit 2_emigres_enrichi.json."""
    pages = lire_csv(resultats / "pages.csv")
    lignes = lire_csv(resultats / "resume_aligne.csv")
    modele = lignes[0]["modele"] if lignes else None
    # le nom du dossier de résultats est « resultats_<modele>_<transcription> »
    source = {"transcription": resultats.name.split(f"{modele}_", 1)[-1] if modele else None, "modele": modele}

    enrichi = [enrichir_dossier(d, pages, lignes, source) for d in meta]
    out = resultats / "2_emigres_enrichi.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(enrichi, fh, ensure_ascii=False, indent=2)
    n = sum(e["enrichissement"]["images_transcrites"] > 0 for e in enrichi)
    print(f"{len(enrichi)} dossiers -> {out} ({n} avec des pages transcrites)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("resultats", type=Path, help="dossier contenant resume.csv et pages.csv")
    parser.add_argument("--meta", type=Path, default=DEFAULT_META,
                        help="chemin de 2_emigres_normalized.json (défaut : dans PICTORIA_DATA_DIR)")
    args = parser.parse_args()

    with open(args.meta, encoding="utf-8") as fh:
        meta = json.load(fh)
    aligner(args.resultats, meta)
    enrichir(args.resultats, meta)


if __name__ == "__main__":
    main()
