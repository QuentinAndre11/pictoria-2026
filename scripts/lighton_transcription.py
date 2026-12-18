"""Transcription (HTR) des pages avec LightOnOCR-3-4B.

Utilisation, depuis la racine du dépôt :
    uv sync --extra lighton_transcription
    uv run python scripts/lighton_transcription.py [--images DOSSIER] [--out DOSSIER]

Par défaut, les images sont lues dans
PICTORIA_DATA_DIR/02_Emigres_Revolution_française/F_7_4954_3_BouchesduRhone
(PICTORIA_DATA_DIR vient du shell ou de `.env`) et un fichier .md par page est écrit dans
outputs/<nom du dossier d'images>_ocr/. Les pages déjà transcrites sont sautées.
"""

import argparse
import gc
import os
from pathlib import Path

import torch
import transformers
from dotenv import load_dotenv
from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration  # noqa: E402
from packaging.version import Version
from PIL import Image, ImageOps
from tqdm import tqdm


# ============================================================
# CONFIGURATION -- A PERSONNALISER SI NECESSAIRE
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)
DATA_DIR = Path(os.environ.get("PICTORIA_DATA_DIR", "/mnt/c/Users/quent/Desktop/hackhaton/data"))

parser = argparse.ArgumentParser(description="Transcription des pages avec LightOnOCR-3-4B")
parser.add_argument(
    "--images", type=Path,
    default=DATA_DIR / "02_Emigres_Revolution_française" / "F_7_4954_3_BouchesduRhone",
    help="dossier des images source",
)
parser.add_argument("--out", type=Path, default=None,
                    help="dossier de sortie (défaut : outputs/<dossier d'images>_ocr)")
args = parser.parse_args()

IMG_ROOT = args.images
OUT_DIR = args.out or PROJECT_ROOT / "outputs" / (IMG_ROOT.name + "_ocr")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_ID = "lightonai/LightOnOCR-3-4B"

EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}

# ""          -> transcription seule (markdown), mode par défaut
# "grounding" -> chaque bloc est précédé de son type et de sa bounding box
# Toute autre consigne est hors distribution pour LightOnOCR-3.
PROMPT = ""

BATCH_SIZE = 8
MAX_SIDE = 2048          # côté max recommandé pour LightOnOCR-3
MAX_NEW_TOKENS = 4096
TEMPERATURE = 0.2
TOP_P = 0.9
SEED = 0


# ============================================================
# VERSIONS / DEVICE
# ============================================================

if Version(transformers.__version__) < Version("5.2"):
    raise RuntimeError(
        f"transformers {transformers.__version__} est trop ancien : "
        "LightOnOCR-3-4B nécessite transformers >= 5.2 "
        "(pip install -U 'transformers>=5.5.4')"
    )


device = (
    "cuda" if torch.cuda.is_available()
    else "mps" if torch.backends.mps.is_available()
    else "cpu"
)

dtype = torch.bfloat16 if device == "cuda" else torch.float32

torch.manual_seed(SEED)

print(f"Device: {device}")
print(f"Dtype: {dtype}")
print(f"Transformers: {transformers.__version__}")


# ============================================================
# MODEL
# ============================================================

print("Chargement du modèle...")

model = Qwen3_5ForConditionalGeneration.from_pretrained(
    MODEL_ID,
    dtype=dtype,
).to(device).eval()

processor = AutoProcessor.from_pretrained(MODEL_ID)
processor.tokenizer.padding_side = "left"   # obligatoire pour la génération en batch

eos = model.generation_config.eos_token_id
eos_ids = torch.tensor(
    [eos] if isinstance(eos, int) else list(eos or []),
    device=device,
)

print(f"Architecture: {model.config.model_type}")
print(f"Classe: {type(model).__name__}")


# ============================================================
# IMAGES
# ============================================================

def out_path(p: Path) -> Path:
    return OUT_DIR / f"{p.stem}.md"


def err_path(p: Path) -> Path:
    return OUT_DIR / f"{p.stem}_error.md"


def write_error(p: Path, msg: str) -> None:
    err_path(p).write_text(msg, encoding="utf-8")


def load_image(path: Path) -> Image.Image:
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    return img


img_paths = sorted(
    p for p in IMG_ROOT.iterdir()
    if p.is_file()
    and p.suffix.lower() in EXTS
    and not out_path(p).exists()
)

print(f"{len(img_paths)} images à traiter")


# ============================================================
# INFERENCE
# ============================================================

truncated_files = []


def to_device(v):
    if not isinstance(v, torch.Tensor):
        return v
    if v.is_floating_point():
        return v.to(device=device, dtype=dtype)
    return v.to(device)


def run_batch(batch_paths):
    # Chargement image par image : une image corrompue ne fait plus échouer tout le batch
    images, paths = [], []
    for p in batch_paths:
        try:
            images.append(load_image(p))
            paths.append(p)
        except Exception as e:
            tqdm.write(f"Image illisible : {p.name} ({e})")
            write_error(p, f"Image illisible : {e!r}")

    if not paths:
        return

    conversations = []
    for img in images:
        content = [{"type": "image", "image": img}]
        if PROMPT:
            content.append({"type": "text", "text": PROMPT})
        conversations.append([{"role": "user", "content": content}])

    inputs = processor.apply_chat_template(
        conversations,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
        padding=True,
        enable_thinking=False,
    )
    inputs = {k: to_device(v) for k, v in inputs.items()}

    with torch.inference_mode():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=MAX_NEW_TOKENS,
            do_sample=True,
            temperature=TEMPERATURE,
            top_p=TOP_P,
        )

    # Suppression des tokens du prompt (padding à gauche => même longueur pour tous)
    generated = output_ids[:, inputs["input_ids"].shape[1]:]

    texts = processor.batch_decode(generated, skip_special_tokens=True)

    for p, text, ids in zip(paths, texts, generated):
        text = text.strip()
        out_path(p).write_text(text, encoding="utf-8")
        err_path(p).unlink(missing_ok=True)   # nettoie une ancienne erreur

        if len(ids) >= MAX_NEW_TOKENS and not torch.isin(ids, eos_ids).any():
            truncated_files.append(p.name)
            tqdm.write(f"Attention : sortie tronquée pour {p.name}")

        tqdm.write(f"\n--- {p.name} ---\n{text[:300]}\n")


# ============================================================
# OOM HANDLING
# ============================================================

def clear_memory():
    gc.collect()
    if device == "cuda":
        torch.cuda.empty_cache()
    elif device == "mps":
        torch.mps.empty_cache()


def is_oom(e: BaseException) -> bool:
    return (
        isinstance(e, torch.cuda.OutOfMemoryError)
        or "out of memory" in str(e).lower()
    )


def process_batch(batch_paths):
    try:
        run_batch(batch_paths)
        return
    except RuntimeError as e:
        if not is_oom(e):
            raise

    # On libère la mémoire APRÈS être sorti du bloc except :
    # dedans, la traceback garde les tenseurs de run_batch en vie.
    clear_memory()

    if len(batch_paths) == 1:
        p = batch_paths[0]
        tqdm.write(f"Échec définitif (OOM) : {p.name}")
        write_error(p, "Out of memory")
        return

    tqdm.write(f"OOM sur un batch de {len(batch_paths)} images, découpage en deux")
    mid = len(batch_paths) // 2
    process_batch(batch_paths[:mid])
    process_batch(batch_paths[mid:])


# ============================================================
# MAIN
# ============================================================

print("\nDébut inférence\n")

for i in tqdm(range(0, len(img_paths), BATCH_SIZE)):
    batch_paths = img_paths[i:i + BATCH_SIZE]
    try:
        process_batch(batch_paths)
    except Exception as e:
        tqdm.write(f"Erreur sur batch {i}: {e!r}")
        for p in batch_paths:
            if not out_path(p).exists():
                write_error(p, repr(e))

if truncated_files:
    print(f"\n{len(truncated_files)} sortie(s) tronquée(s) "
          f"(augmenter MAX_NEW_TOKENS) : {', '.join(truncated_files)}")

print("\nTerminé !")