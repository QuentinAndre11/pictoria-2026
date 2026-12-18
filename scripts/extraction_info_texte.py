"""Extraction d'informations (sujet, type, personnes, lieux) des transcriptions avec un LLM local.

Le modèle (gemma4 par défaut) est servi par Ollama : `ollama serve`, puis `ollama pull gemma4`.

Utilisation, depuis la racine du dépôt :
    uv sync --extra extraction_info_text
    uv run python scripts/extraction_info_texte.py [--input DOSSIER] [--out DOSSIER]

Par défaut, lit les transcriptions de outputs/F_7_4954_3_BouchesduRhone_ocr/ (sortie de
lighton_transcription.py) et écrit un JSON par page dans
outputs/F_7_4954_3_BouchesduRhone_analyses/. Les pages déjà traitées sont sautées.
Ces JSON s'ouvrent dans le visualiseur htr_frontend/.
"""

import argparse
import json
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Optional
from strands import Agent
from strands.models.ollama import OllamaModel
from strands.types.exceptions import MaxTokensReachedException


class Lieu(BaseModel):
    nom: str = Field(default="", description="Nom du lieu identifié")
    type: str = Field(default="", description="Type du lieu identifié")

class Personne(BaseModel):
    nom: Optional[str] = Field(default=None, description="Nom de famille ou None")
    prenom: Optional[str] = Field(default=None, description="Prénom ou None")
    sexe: Optional[str] = Field(default=None, description="'H', 'F', ou None si inconnu")
    age: Optional[str] = Field(default=None, description="Âge (ex: '34 ans') ou None")
    date_naissance: Optional[str] = Field(default=None, description="Date de naissance ou None")
    profession: Optional[str] = Field(default=None, description="Profession ou None")
    lieux: list[Lieu] = Field(default_factory=list, description="Lieux associés à la personne")

class Transcript(BaseModel):
    subject: str = Field(default="", description="Sujet du document")
    type: str = Field(default="", description="Type du document (rapport, procès-verbal, etc.)")
    score: float = Field(default=0.0, description="Qualité de la transcription entre 0.0 et 5.0")
    personnes: list[Personne] = Field(default_factory=list, description="Liste des personnes apparaissant dans le document")
    lieux: list[Lieu] = Field(default_factory=list, description="Lieux apparaissant dans le document")



model = OllamaModel(
    host="http://localhost:11434",
    max_tokens=4000,
    temperature=0.0,  # Important pour stabiliser le JSON sur les modèles locaux
    model_id="gemma4:latest",
    options={"num_ctx": 32768},
)

agent = Agent(
    model=model,
    system_prompt=(
        "Tu es un assistant en charge de tâches de natural language processing. "
        "Tu dois identifier le sujet du document, le type (par exemple, rapport, procès verbal, etc.), "
        "les entités nommées, et le score de la transcription (qualité, fautes, lisibilité). "
        "Si la transcription est totalement invalide, mets juste le score à 0.0." 
        "Si les informations ne sont pas disponibles, tu peux laisser le champ vide (chaîne vide par exemple)."
        "Les informations nécessaires sauf si introuvables: sujet et type de document, score de transcription, personnes (nom, prénom, sexe, âge, date de naissance, profession, lieux associés), lieux (nom et type de lieu)."
    ),
    structured_output_model=Transcript,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_ROOT / "outputs" / "F_7_4954_3_BouchesduRhone_ocr"


def main() -> None:
    parser = argparse.ArgumentParser(description="Extraction d'informations des transcriptions (Ollama)")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                        help="dossier des transcriptions (.md, .txt...)")
    parser.add_argument("--out", type=Path, default=None,
                        help="dossier de sortie (défaut : outputs/<entrée sans _ocr>_analyses)")
    args = parser.parse_args()

    input_root = args.input
    output_root = args.out or PROJECT_ROOT / "outputs" / (input_root.name.removesuffix("_ocr") + "_analyses")
    output_root.mkdir(parents=True, exist_ok=True)

    for t in sorted(input_root.iterdir()):
        out_file = output_root / f"{t.stem}.json"
        if out_file.exists() or not t.is_file() or t.stem.endswith("_error"):
            continue

        # Réinitialise la mémoire de l'agent entre chaque fichier !
        agent.messages.clear()

        transcript_text = t.read_text(encoding="utf-8")

        print(f"Traitement de : {t}")
        prompt = f"Analyse la transcription suivante :\n[TRANSCRIPTION]\n{transcript_text}"

        try:
            agent_response = agent(prompt)
            data = agent_response.structured_output.model_dump()
            print(json.dumps(data, ensure_ascii=False, indent=2))
        except MaxTokensReachedException:
            # Réponse tronquée : on garde le texte brut pour inspection, dans un fichier à part.
            partial = agent.messages[-1]["content"][0].get("text", "")
            (output_root / f"{t.stem}_tronque.txt").write_text(partial, encoding="utf-8")
            print(f"Réponse tronquée pour {t.name}")
            continue

        out_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
