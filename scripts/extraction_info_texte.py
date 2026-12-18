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

INPUT_ROOT = Path("../data/F_7_4954_3_BouchesduRhone_ocr") # transcriptions ici (testé avec .md mais aussi .txt e.g.)
OUTPUT_ROOT = Path("../outputs/F_7_4954_3_BouchesduRhone_ocr") # enregistrement ici

if __name__ == "__main__":
    for t in Path(INPUT_ROOT).iterdir():
        if (OUTPUT_ROOT / t.name).exists() or not t.is_file():
            continue

        # Réinitialise la mémoire de l'agent entre chaque fichier !
        agent.messages.clear()

        with open(t, "r", encoding="utf-8") as file:
            transcript_text = file.read()

        print(f"Traitement de : {t}")
        prompt = f"Analyse la transcription suivante :\n[TRANSCRIPTION]\n{transcript_text}"

        try:
            agent_response = agent(prompt)
            data = agent_response.structured_output.model_dump()
            print(json.dumps(data, ensure_ascii=False, indent=2))
        except MaxTokensReachedException:
            partial_response = agent.messages[-1]["content"][0]["text"]
            data = partial_response = agent.messages[-1]["content"][0]["text"]
        # Sauvegarde (attention : écrase le fichier d'origine dans data/)
        with open(OUTPUT_ROOT / t.name, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
