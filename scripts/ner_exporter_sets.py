"""Exporte les dossiers d'émigrés enrichis en deux CSV à plat.

Entrée :
    RESULTATS/2_emigres_enrichi.json   sortie de scripts/enrichir_metadata.py
Sorties (dans RESULTATS) :
    set_pages.csv       une ligne par image transcrite
    set_personnes.csv   une ligne par personne ; id_personne = <dossier>-E<i> (émigré attendu),
                        -F<i> (famille ou proche) ou -A<i> (autre personne)

Utilisation :
    uv run python scripts/ner_exporter_sets.py RESULTATS
"""

import argparse
import csv
import json
from pathlib import Path

DOSSIER = ["cote", "numero_dossier", "description", "url_slv"]
"""Champs du dossier répétés sur chaque ligne des deux jeux."""


def joindre(valeurs, sep: str = " ; ") -> str:
    """Joint les valeurs non vides (les doublons sont gardés)."""
    return sep.join(str(x) for x in valeurs if x)


def fiche(x: dict) -> str:
    """Fiche courte d'une personne d'une pièce : « NOM Prénom (mention, profession, lieux) »."""
    infos = [x.get("mention"), x.get("profession"), ", ".join(x["lieux"])]
    nom = f"{x['nom']} {x['prenom'] or ''}".strip()
    return nom + (f" ({', '.join(i for i in infos if i)})" if any(infos) else "")


def lignes_pages(d: dict):
    """Lignes de set_pages.csv pour un dossier enrichi : une par image transcrite."""
    for p in d["enrichissement"]["pieces"]:
        ps = p["personnes"]
        yield {
            "image": p["image"], **{k: d.get(k) for k in DOSSIER},
            "emigres_attendus": joindre((x["personne"] for x in d["personnes"]), " | "),
            "type_document": p["type"], "statut": p["statut"], "resume": p["resume"],
            "emigres_trouves": joindre((fiche(x) for x in ps if x["est_emigre"]), " | "),
            "autres_personnes": joindre((fiche(x) for x in ps if not x["est_emigre"]), " | "),
            "professions": joindre(dict.fromkeys(x["profession"] for x in ps)),
            "lieux": joindre(dict.fromkeys(l for x in ps for l in x["lieux"])),
            "formes_lues_corrigees": joindre(f"{x['nom_lu']} → {x['nom']} {x['prenom'] or ''}".strip()
                                             for x in ps if x.get("nom_lu"))}


def lignes_personnes(d: dict):
    """Lignes de set_personnes.csv pour un dossier enrichi : émigrés attendus, famille, autres."""
    e = d["enrichissement"]
    cle = d.get("numero_dossier") or d["premiere_image"].split(".")[0]
    base = {**{k: d.get(k) for k in DOSSIER},
            "composition_dossier": joindre(f"{t} ×{n}" for t, n in e["composition"].items()),
            "indices_decision": joindre(e["indices_decision"], " | "),
            "images_transcrites": e["images_transcrites"], "nbre_vues": d.get("nbre_vues")}

    for i, p in enumerate(d["personnes"], 1):          # émigrés : toujours présents
        x = p["extrait"]
        yield {**base, "id_personne": f"{cle}-E{i}", "role": "émigré", "source": "métadonnées",
               "nom": p["nom"], "prenom": p.get("prenom"), "mention": p.get("mention") or x["mention"],
               "surnom": p.get("surnom"), "sexe": x["sexe"], "age": x["age"],
               "date_naissance": x["date_naissance"], "etat_civil": x["etat_civil"],
               "professions": joindre(x["professions"]), "lieux": joindre(x["lieux"]),
               "formes_lues": joindre(x["formes_lues"]), "images_sources": joindre(x["images_sources"]),
               "a_verifier": joindre([a for a in e["a_verifier"] if p["nom"] in a or "émigré" in a] +
                                     [f"{c} contradictoire" for c in x["conflits"]])}

    for role, cle_r, lettre in (("famille / proche", "famille_et_proches", "F"),
                                ("autre", "autres_personnes", "A")):
        for i, p in enumerate(e[cle_r], 1):             # personnes trouvées par extraction
            yield {**base, "id_personne": f"{cle}-{lettre}{i}", "role": role, "source": "extraction",
                   "nom": p["nom"], "prenom": p["prenom"], "mention": p["mention"],
                   "professions": joindre(p["professions"]), "lieux": joindre(p["lieux"]),
                   "images_sources": joindre(p["images"])}


def ecrire_csv(chemin: Path, lignes: list[dict]) -> None:
    """Écrit un CSV UTF-8 ; l'en-tête est l'union ordonnée des clés des lignes."""
    colonnes = list(dict.fromkeys(k for ligne in lignes for k in ligne))
    with open(chemin, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=colonnes)
        w.writeheader()
        w.writerows(lignes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("resultats", type=Path, help="dossier de résultats contenant 2_emigres_enrichi.json")
    args = parser.parse_args()

    with open(args.resultats / "2_emigres_enrichi.json", encoding="utf-8") as fh:
        data = json.load(fh)
    for nom, lignes_de in (("set_pages.csv", lignes_pages), ("set_personnes.csv", lignes_personnes)):
        lignes = [ligne for d in data for ligne in lignes_de(d)]
        ecrire_csv(args.resultats / nom, lignes)
        print(f"{len(lignes)} lignes -> {args.resultats / nom}")


if __name__ == "__main__":
    main()
