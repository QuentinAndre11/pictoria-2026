"""Extrait les personnes de chaque page d'un dossier d'émigré avec un LLM (Mistral), guidé par les métadonnées.

Différences avec scripts/extraction_info_texte.py (Gemma 4 via Strands) : le prompt donne au
modèle les émigrés attendus du dossier de la page (tirés de 2_emigres_normalized.json), la
sortie est validée et normalisée (sexe, âge, état civil déduit de la mention), et les résultats
sont des CSV prêts pour scripts/enrichir_metadata.py.

Entrées :
    TRANSCRIPTIONS/*.md        une transcription par page (sortie de lighton_transcription.py ;
                               défaut : outputs/F_7_4954_3_BouchesduRhone_ocr)
    2_emigres_normalized.json  sortie de scripts/normalize_metadata.py (défaut : dans
                               PICTORIA_DATA_DIR/02_Emigres_Revolution_française, ou --meta)
Sorties (dans outputs/resultats_<modèle>_<TRANSCRIPTIONS>/, ou --out) :
    <page>.json                type de page, sujet et personnes extraites
    resume.csv                 une ligne par personne extraite
    pages.csv                  une ligne par page, avec son statut (ok, erreur, degenere, archivistique)

Utilisation :
    uv sync --extra ner_emigres
    uv run python scripts/ner_extraction_emigres.py [TRANSCRIPTIONS]                     # Ollama local
    uv run python scripts/ner_extraction_emigres.py [TRANSCRIPTIONS] --backend mistral   # API Mistral
(avec --backend mistral, la clé est lue dans MISTRAL_API_KEY, du shell ou de `.env`)
"""

import argparse
import csv
import json
import os
import re
import time
from pathlib import Path
from typing import Literal, Optional, get_args

from dotenv import load_dotenv
from pydantic import BaseModel, field_validator, model_validator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)
DATA_DIR = Path(os.environ.get("PICTORIA_DATA_DIR", "/mnt/c/Users/quent/Desktop/hackhaton/data"))
DEFAULT_META = DATA_DIR / "02_Emigres_Revolution_française" / "2_emigres_normalized.json"
DEFAULT_TRANSCRIPTIONS = PROJECT_ROOT / "outputs" / "F_7_4954_3_BouchesduRhone_ocr"

TypePage = Literal["couverture", "petition", "certificat", "deliberation", "arrete",
                   "acte_etat_civil", "acte_notarie", "correspondance", "liste", "autre"]

MODELE_PAR_DEFAUT = {"ollama": "mistral-nemo", "mistral": "mistral-small-latest"}

PROMPT = '''You are an archivist specialising in the French Revolution. You will receive the transcription (produced by handwriting recognition, so it may contain errors) of a dossier from the French National Archives about a presumed émigré.

Expected presumed émigré(s), from archival metadata: {NOM_CSV}
Dossier number: {DOSSIER}

Task: list every person mentioned in the dossier and, for each one, extract name, first name, sex, age (or birth date), profession and the places linked to that person.

Rules:
1. Include only real persons named in the text. Ignore signatures you cannot read and anonymous officials ("le directeur", "l'agent national") unless they are named.
2. Link spelling variants of the expected émigré (e.g. Roulau, Rolland for ROULAN) to a single person; do not create duplicates. Set est_emigre = true only for the expected émigré(s).
3. Sex: use only explicit clues (Citoyen/Citoyenne, épouse, veuve, fils/fille, grammatical agreement). If there is no clue, use null. Never guess from the first name alone.
4. Age: only if an age is explicitly stated ("âgé de 45 ans"). If a birth date is given instead, fill date_naissance in ISO format. Never compute or estimate an age.
5. Profession: copy as written, keeping historical qualifiers such as "ci-devant". A plural qualifier ("les citoyens X et Y, ci-devant officiers") applies to every person listed.
6. Places: attach to each person only the places explicitly linked to them (residence, birth, emigration, property). Use the modern spelling (St Chamas → Saint-Chamas).
7. Ignore later archival additions: stamps (e.g. "EMPIRE FRANÇAIS", "Direction générale des Archives"), call numbers and page numbers.
8. If information is illegible, ambiguous or absent, use null or an empty list. Never invent.

Transcription:
"""
{TEXTE}
"""

Also give type_page: couverture (cover with number, pieces and name); petition; certificat
(incl. certificat d'affiche); deliberation (extrait des registres of a commune or district);
arrete (decision of the department); acte_etat_civil (baptism/birth record); acte_notarie;
correspondance; liste; autre. Give sujet (one French sentence, max 25 words), and for each
person mention (civil-status or family qualifier as written, e.g. "veuve Monteil",
"épouse de Henry Roulan", "née Clavel"; else null).

Return only JSON:
{"type_page":"","sujet":"","personnes":[{"nom":"","prenom":null,"mention":null,"sexe":"H|F|null",
"age":null,"date_naissance":null,"profession":null,"lieux":[],"est_emigre":true}]}'''
"""Consigne envoyée au modèle ; {NOM_CSV}, {DOSSIER} et {TEXTE} sont remplacés pour chaque page."""


class Personne(BaseModel):
    """Une personne extraite d'une page."""
    nom: str
    prenom: Optional[str] = None
    mention: Optional[str] = None
    sexe: Optional[Literal["H", "F"]] = None
    age: Optional[int] = None
    date_naissance: Optional[str] = None
    profession: Optional[str] = None
    lieux: list[str] = []
    est_emigre: bool
    etat_civil: Optional[str] = None            # déduit de la mention

    @field_validator("sexe", mode="before")
    @classmethod
    def norm_sexe(cls, v):
        """« homme », « m »… -> H ; « femme », « f »… -> F ; sinon None."""
        s = str(v or "").strip().lower()
        return "H" if s in {"h", "m", "homme", "masculin"} else "F" if s in {"f", "femme", "féminin"} else None

    @field_validator("age", mode="before")
    @classmethod
    def norm_age(cls, v):
        """« 45 ans » -> 45 ; None si aucun nombre."""
        m = re.search(r"\d+", str(v or ""))
        return int(m.group()) if m else None

    @model_validator(mode="after")
    def depuis_mention(self):
        """Déduit l'état civil de la mention, et le sexe s'il manque (veuve, épouse, fils…)."""
        m = (self.mention or "").lower()
        self.etat_civil = ("veuf" if "veu" in m else
                           "marie" if any(k in m for k in ("épou", "femme de", "mari de")) else None)
        if self.sexe is None:
            if any(k in m for k in ("veuve", "épouse", "née", "fille")):
                self.sexe = "F"
            elif any(k in m for k in ("veuf", "époux", "fils")):
                self.sexe = "H"
        return self


class Page(BaseModel):
    """Réponse du modèle pour une page."""
    type_page: TypePage = "autre"
    sujet: Optional[str] = None
    personnes: list[Personne] = []

    @field_validator("type_page", mode="before")
    @classmethod
    def norm_type(cls, v):
        """Un type inconnu devient « autre »."""
        return v if v in get_args(TypePage) else "autre"


def num_image(nom: str) -> int:
    """Numéro d'une image à partir de son nom : « FRAN_0451_068606_L.md » -> 68606."""
    return int(re.search(r"(\d+)(?:_L)?(?:\.\w+)?$", nom).group(1))


def trouver_dossier(fichier: str, meta: list[dict]) -> dict | None:
    """Dossier dont la plage d'images contient `fichier`, ou None."""
    n = num_image(Path(fichier).stem)
    return next((d for d in meta if d.get("derniere_image")
                 and num_image(d["premiere_image"]) <= n <= num_image(d["derniere_image"])), None)


def a_ignorer(texte: str) -> str | None:
    """Raison de ne pas envoyer la page au modèle (« archivistique » ou « degenere »), ou None."""
    if any(k in texte.upper() for k in ("MICROFILME", "FICHE DESCRIPTIVE")):
        return "archivistique"
    mots = re.findall(r"\w+", texte)
    if len(mots) > 50 and len(set(mots)) / len(mots) < 0.2:   # HTR qui boucle sur les mêmes mots
        return "degenere"
    return None


def appeler_llm(prompt: str, backend: str, modele: str, client=None) -> str:
    """Envoie le prompt au modèle et renvoie sa réponse JSON (texte brut)."""
    if backend == "mistral":
        for i in range(3):                       # réessayer si limite de débit (429)
            try:
                c = client.chat.complete(model=modele, messages=[{"role": "user", "content": prompt}],
                                         response_format={"type": "json_object"},
                                         temperature=0).choices[0].message.content
                return c if isinstance(c, str) else "".join(x.text for x in c if getattr(x, "type", "") == "text")
            except Exception as e:
                if "429" not in str(e) or i == 2:
                    raise
                time.sleep(5 * (i + 1))
    import ollama
    return ollama.chat(model=modele, messages=[{"role": "user", "content": prompt}],
                       format=Page.model_json_schema(), keep_alive="30m",
                       options={"temperature": 0, "num_ctx": 8192}).message.content


def ecrire_csv(chemin: Path, lignes: list[dict]) -> None:
    """Écrit un CSV UTF-8 ; l'en-tête est l'union ordonnée des clés des lignes."""
    colonnes = list(dict.fromkeys(k for ligne in lignes for k in ligne))
    with open(chemin, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=colonnes)
        w.writeheader()
        w.writerows(lignes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("transcriptions", type=Path, nargs="?", default=DEFAULT_TRANSCRIPTIONS,
                        help="dossier des transcriptions .md (défaut : outputs/F_7_4954_3_BouchesduRhone_ocr)")
    parser.add_argument("--meta", type=Path, default=DEFAULT_META,
                        help="chemin de 2_emigres_normalized.json (défaut : dans PICTORIA_DATA_DIR)")
    parser.add_argument("--backend", choices=["ollama", "mistral"], default="ollama")
    parser.add_argument("--model", help="nom du modèle (défaut : mistral-nemo / mistral-small-latest)")
    parser.add_argument("--out", type=Path, help="dossier de sortie")
    args = parser.parse_args()

    modele = args.model or MODELE_PAR_DEFAUT[args.backend]
    out = args.out or PROJECT_ROOT / "outputs" / f"resultats_{modele.replace(':', '_')}_{args.transcriptions.name}"
    out.mkdir(parents=True, exist_ok=True)
    with open(args.meta, encoding="utf-8") as fh:
        meta = json.load(fh)
    client = None
    if args.backend == "mistral":
        from mistralai.client import Mistral
        if not os.environ.get("MISTRAL_API_KEY"):
            parser.error("MISTRAL_API_KEY manquante (shell ou .env)")
        client = Mistral(api_key=os.environ["MISTRAL_API_KEY"])

    lignes, pages = [], []
    for f in sorted(args.transcriptions.glob("*.md")):
        texte = f.read_text(encoding="utf-8")
        d = trouver_dossier(f.name, meta)
        base = {"fichier": f.name,
                "dossier": (d.get("numero_dossier") or d["cote"]) if d else "inconnu",
                "nom_csv": " | ".join(p["personne"] for p in d["personnes"]) if d else "inconnu",
                "mention_csv": " | ".join(p.get("mention") or "" for p in d["personnes"]) if d else ""}

        if raison := a_ignorer(texte):
            print(f"{f.name}: ignoré ({raison})")
            pages.append({**base, "statut": raison})
            continue

        prompt = PROMPT.replace("{NOM_CSV}", base["nom_csv"]).replace("{DOSSIER}", base["dossier"]).replace("{TEXTE}", texte)
        t = time.time()
        try:
            res = Page.model_validate_json(appeler_llm(prompt, args.backend, modele, client))
        except Exception as e:
            print(f"{f.name}: ERREUR {e}")
            pages.append({**base, "statut": "erreur"})
            continue
        duree = round(time.time() - t, 1)
        print(f"{f.name}: [{res.type_page}] {len(res.personnes)} personnes, {duree}s — {res.sujet}")

        (out / f"{f.stem}.json").write_text(res.model_dump_json(indent=2), encoding="utf-8")
        pages.append({**base, "statut": "ok", "type_page": res.type_page, "sujet": res.sujet,
                      "n_personnes": len(res.personnes)})
        lignes += [{**base, "type_page": res.type_page, **p.model_dump(), "lieux": "; ".join(p.lieux),
                    "modele": modele, "duree_s": duree} for p in res.personnes]
        if args.backend == "mistral":
            time.sleep(1)                        # éviter la limite de débit de l'API

    statuts = [p["statut"] for p in pages]
    print(f"\n{modele} sur {args.transcriptions.name}: {statuts.count('ok')} OK, {statuts.count('erreur')} invalides, "
          f"{len(statuts) - statuts.count('ok') - statuts.count('erreur')} ignorées")
    for nom, rows in (("resume.csv", lignes), ("pages.csv", pages)):
        if rows:
            ecrire_csv(out / nom, rows)
            print(f"{len(rows)} lignes -> {out / nom}")


if __name__ == "__main__":
    main()
