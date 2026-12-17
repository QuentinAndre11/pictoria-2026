"""Connexion à l'API Arkindex à partir du fichier `.env` du projet.

Variables attendues dans `.env` (à la racine du dépôt) :
    ARKINDEX_URL            URL de l'instance (ex. https://pictoria-doc.huma-num.fr)
    ARKINDEX_TOKEN          jeton API personnel (ne jamais l'afficher ni le commiter)
    ARKINDEX_WORKER_RUN_ID  WorkerRun d'un process « Local » : obligatoire pour écrire
                            (métadonnées, classes, transcriptions…)

Utilisation dans un script ou un notebook :

    from arkindex_env import get_client, get_worker_run_id
    cli = get_client()
    for corpus in cli.request("ListCorpus"):
        print(corpus["name"])
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from arkindex import ArkindexClient
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


def load_env() -> None:
    """Charge `.env` sans écraser les variables déjà définies dans le shell."""
    if not ENV_FILE.exists():
        raise FileNotFoundError(f"Fichier introuvable : {ENV_FILE}")
    load_dotenv(ENV_FILE, override=False)


def _require(name: str) -> str:
    load_env()
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Variable {name} absente ou vide dans {ENV_FILE}")
    return value


@lru_cache(maxsize=1)
def get_client() -> ArkindexClient:
    """Client Arkindex authentifié (mis en cache : un seul téléchargement du schéma)."""
    return ArkindexClient(token=_require("ARKINDEX_TOKEN"), base_url=_require("ARKINDEX_URL"))


def get_worker_run_id() -> str:
    return _require("ARKINDEX_WORKER_RUN_ID")


if __name__ == "__main__":
    # Test rapide de la connexion : `uv run python scripts/arkindex_env.py`
    cli = get_client()
    user = cli.request("RetrieveUser")
    print(f"Connecté à {os.environ['ARKINDEX_URL']} en tant que {user['display_name']}")
    for corpus in cli.request("ListCorpus"):
        print(f"  {corpus['id']}  {corpus['name']}")
