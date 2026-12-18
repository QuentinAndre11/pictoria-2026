"""Génère la présentation PictorIA 2026, version 2 (10 minutes, PPTX importable dans Canva).

    uv sync --extra presentation && uv run python presentation/build_deck_v2.py

Entrées : figures/ et les CSV de métadonnées. Sorties : figures/deck_v2/ et PictorIA_2026_Emigres_Surete_v2.pptx
14 diapos pour l'exposé, puis 3 annexes pour les questions. La version longue est dans version_longue.md.
Les encadrés jaunes « À COMPLÉTER » sont des trous à remplir.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from normalize_metadata import DEFAULT_DATA_DIR  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
DECK = FIG / "deck_v2"  # recadrages et graphiques générés
DECK.mkdir(exist_ok=True)
OUT = HERE / "PictorIA_2026_Emigres_Surete_v2.pptx"

# Palette : marron très foncé (texte), marron foncé, beige, blanc cassé
INK = "2A1A10"
DARK = "5C3A21"
BEIGE = "D8C3A0"
OFF = "FAF6EE"
EMI = DARK
SUR = "8A6438"
MUTED = "7A6250"
TINT = "F1E8D8"
EMI_T = "EFE4D0"
SUR_T = "F4ECDD"
WHITE = OFF
CARD_DARK = "3E2A1B"
TODO_FILL, TODO_LINE, TODO_TXT = "FFF1B8", "B88A00", "6E5200"
HEAD, BODY, MONO = "Cambria", "Calibri", "Courier New"
NB = "\u00a0"
D = DEFAULT_DATA_DIR  # variable PICTORIA_DATA_DIR (shell ou .env)
SRC_EMI = D / "02_Emigres_Revolution_française/F_7_5618_Seine/FRAN_F_7_5618_0129.jpg"
SRC_SUR = D / "06_Fichier_Central_Surete/JPEG/FRAN_0610_19940448_1_Dossier_10/FRAN_0610_0000174_L.jpg"
CSV_SUR = D / "06_Fichier_Central_Surete/Fichier_Central_Sureté_metadonnees.csv"
PARTS = ["Explorer", "Détecter", "Lire"]


def rgb(h):
    return RGBColor.from_string(h)


# ---------- recadrages ----------
def crop(src, box, name):
    out = DECK / name
    Image.open(src).crop(box).save(out)
    return out


def thumb(src, name, hmax=1100):
    im = Image.open(src)
    im.thumbnail((hmax, hmax))
    out = DECK / name
    im.save(out)
    return out


IMG_SUR_PAGE = thumb(SRC_SUR, "surete_lettre_isere.png")
IMG_EMI_FULL = FIG / "annot_FRAN_F_7_5618_0129.png"
IMG_SUR_MAP = crop(FIG / "clustering/sureté/clusters.png", (600, 325, 1235, 900), "surete_map.png")
IMG_YOLO_EMP = crop(FIG / "yolo_empreintes_fond.jpg", (0, 482, 672, 960), "yolo_empreintes.png")
IMG_REACT = crop(FIG / "screen_react_sortie_htr.png", (0, 100, 1760, 1132), "react_entites.png")


def cover(path, w, h, cx, cy, x0=0, x1=None):
    """Recadre `path` au rapport w/h autour du centre (cx, cy), en ne gardant que la bande [x0, x1]."""
    im = Image.open(path).convert("L")
    x1 = x1 or im.width
    cw = x1 - x0
    ch = cw * h / w
    top = max(0, min(im.height - ch, cy - ch / 2))
    return im.crop((x0, int(top), x1, int(top + ch))).resize((w, h), Image.LANCZOS)


def band_image():
    """Bandeau d'avancement : Révolution à gauche, Sûreté à droite, en filigrane, fondu vers le centre."""
    W, H = 2400, 216
    half = W // 2
    left = cover(SRC_EMI, half, H, 0, 2400, 380, 2350)
    right = cover(SRC_SUR, half, H, 0, 470, 150, 2250)
    gray = Image.new("L", (W, H))
    gray.paste(left, (0, 0))
    gray.paste(right, (half, 0))
    bg = Image.new("RGB", (W, H), "#" + OFF)
    ink = Image.new("RGB", (W, H), "#" + DARK)
    mask = Image.new("L", (W, H))
    px = mask.load()
    g = gray.load()
    for x in range(W):
        d = abs(x - W / 2) / (W / 2)
        fade = max(0.0, min(1.0, (d - 0.28) / 0.45))
        for y in range(H):
            v = fade * fade * (255 - g[x, y]) / 255
            px[x, y] = int(255 * min(1.0, 0.45 * v * 1.6))
    out = Image.composite(ink, bg, mask)
    path = DECK / "bandeau.png"
    out.save(path)
    return path


BAND = band_image()


# ---------- graphique : dossiers de la Sûreté ouverts par année ----------
def chart_surete():
    """Barres empilées : dossiers ouverts par année (année de début), dont ceux au nom de GARCIA."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    s = pd.read_csv(CSV_SUR, dtype=str)
    y = s["description"].str.extract(r"\((\d{4})-(\d{4})\)\s*$").astype(float)
    s["debut"] = y[0]
    s["garcia"] = s["description"].str.extract(r"Dossier [^ ]+ - (\S+)")[0].isin(["GARCIA", "GARCÍA"])
    s = s[(s["debut"] >= 1890) & (s["debut"] <= 1940)]
    t = (s.groupby(["debut", "garcia"]).size().unstack(fill_value=0)
         .reindex(range(1890, 1941), fill_value=0))
    t.columns = ["autres", "garcia"]
    tot = t.sum(axis=1)

    ink, muted, grid = "#" + INK, "#" + MUTED, "#E6D8C0"
    plt.rcParams.update({"font.family": "Carlito", "font.size": 12})
    fig, ax = plt.subplots(figsize=(7.6, 4.9), dpi=200)
    fig.patch.set_facecolor("#" + OFF)
    ax.set_facecolor("#" + OFF)
    x = t.index.to_numpy()
    ax.bar(x, t["garcia"], width=0.8, color="#" + DARK, edgecolor="#" + OFF, linewidth=0.6,
           label="dossiers au nom de GARCIA")
    ax.bar(x, t["autres"], bottom=t["garcia"], width=0.8, color="#C9A878", edgecolor="#" + OFF, linewidth=0.6,
           label="autres dossiers")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(muted)
    ax.tick_params(colors=muted)
    ax.yaxis.grid(True, color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlim(1889, 1945)
    ax.set_ylim(0, 1550)
    ax.set_xticks(range(1890, 1941, 10))
    ax.set_ylabel("dossiers ouverts dans l'année", color=muted)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v):,}".replace(",", " ")))
    ax.legend(frameon=False, loc="upper left", labelcolor=ink)

    for year in (1934, 1939):
        ax.annotate(f"{tot[year]:,}".replace(",", " "), (year, tot[year]), xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom", fontsize=11, color=ink)
    ax.annotate("Retirade", (1938.5, tot[1939] - 60), xytext=(1931, tot[1939] - 60), va="center", fontsize=11,
                color=muted, arrowprops={"arrowstyle": "-", "color": muted, "lw": 0.8})
    ax.annotate("fichier\nsaisi", (1940, tot[1940]), xytext=(4, 0), textcoords="offset points", ha="left",
                va="bottom", fontsize=11, color=muted)
    fig.tight_layout()
    out = DECK / "surete_dossiers_par_annee.png"
    fig.savefig(out, facecolor="#" + OFF)
    plt.close(fig)
    return out


IMG_CHRONO = chart_surete()


# ---------- primitives ----------
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]

# Mise en page d'un contenu entre y = 1,55 et 7,05, placé sous le bandeau entre 2,0 et 7,15.
XF = {"on": False}
Y_OLD0, Y_OLD1, Y_NEW0, Y_NEW1 = 1.55, 7.05, 2.0, 7.15
K = (Y_NEW1 - Y_NEW0) / (Y_OLD1 - Y_OLD0)


def Y(y):
    return Y_NEW0 + (y - Y_OLD0) * K if XF["on"] else y


def H(h):
    return h * K if XF["on"] else h


def new_slide(bg=OFF):
    XF["on"] = False
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(bg)
    return s


def text(slide, x, y, w, h, paras, size=16, color=INK, font=BODY, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space_after=4, name=None, raw=False):
    """paras : liste de paragraphes ; un paragraphe = str ou liste de (texte, {bold, color, size, italic, font})."""
    if not raw:
        y, h = Y(y), H(h)
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.space_after = Pt(space_after)
        runs = [(p, {})] if isinstance(p, str) else p
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", False)
            f.italic = o.get("italic", False)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def box(slide, x, y, w, h, fill=None, line=None, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE, dash=False,
        lw=1.25, raw=False):
    if not raw:
        y, h = Y(y), H(h)
    sh = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
        if dash:
            sh.line.dash_style = MSO_LINE.DASH
    else:
        sh.line.fill.background()
    st = sh._element.find(qn("p:style"))
    if st is not None:
        sh._element.remove(st)
    sh.text_frame.text = ""
    return sh


def label_in(sh, label, color, size=12, bold=True, align=PP_ALIGN.CENTER):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = label
    r.font.name, r.font.size, r.font.bold = BODY, Pt(size), bold
    r.font.color.rgb = rgb(color)


def tag(slide, label, x, y, color):
    """Motif « tampon » : étiquette encadrée, en capitales, couleur du corpus."""
    w = 0.13 * len(label) + 0.45
    sh = box(slide, x, y, w, 0.36, line=color, radius=0.15, lw=1.75)
    label_in(sh, label, color)
    return w


def todo(slide, x, y, w, h, label, size=12):
    sh = box(slide, x, y, w, h, fill=TODO_FILL, line=TODO_LINE, dash=True, radius=0.06)
    sh.name = "A_COMPLETER"
    label_in(sh, "À COMPLÉTER : " + label, TODO_TXT, size=size, bold=False, align=PP_ALIGN.LEFT)
    return sh


def picture(slide, path, x, y, w, h, align="center", border=None):
    """Insère l'image en conservant ses proportions dans la boîte (x, y, w, h)."""
    y, h = Y(y), H(h)
    iw, ih = Image.open(path).size
    r = min(w / iw, h / ih)
    pw, ph = iw * r, ih * r
    px = x + (w - pw) / 2 if align == "center" else (x if align == "left" else x + w - pw)
    py = y + (h - ph) / 2
    pic = slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        pic.line.color.rgb = rgb(border)
        pic.line.width = Pt(0.75)
    return px, py, pw, ph


def content_slide(part, t):
    """Diapo de contenu : bandeau d'avancement (part = 0, 1, 2 ; None = toutes égales), puis titre."""
    s = new_slide(OFF)
    s.shapes.add_picture(str(BAND), 0, 0, prs.slide_width, Inches(1.2)).name = "Bandeau"
    pw, gap = 3.35, 0.2
    x0 = (13.333 - (3 * pw + 2 * gap)) / 2
    for i, name in enumerate(PARTS):
        x = x0 + i * (pw + gap)
        cur = part is None or i == part
        if cur:
            sh = box(s, x, 0.38, pw, 0.46, fill=DARK, radius=0.5, raw=True)
            label_in(sh, f"{i + 1} · {name}", OFF, size=14)
        else:
            sh = box(s, x, 0.38, pw, 0.46, fill=OFF, line=BEIGE, radius=0.5, raw=True)
            label_in(sh, f"{i + 1} · {name}", "A8957F", size=14, bold=False)
        sh.name = f"Avancement {i + 1}"
    text(s, 0.6, 1.3, 12.1, 0.6, [[(t, {"bold": True})]], size=30, color=INK, font=HEAD, name="Titre", raw=True)
    XF["on"] = True
    return s


def bars(slide, items, x, y, label_w, bar_w, row_h, color, vmax, size=14, val_w=1.4):
    for i, (label, v, *rest) in enumerate(items):
        yy = y + i * row_h
        text(slide, x, yy, label_w - 0.12, row_h, label, size=size, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT)
        bw = max(0.05, v / vmax * bar_w)
        box(slide, x + label_w, yy + row_h * 0.2, bw, row_h * 0.6, fill=color, radius=0.15)
        val = rest[0] if rest else f"{v:,}".replace(",", NB)
        text(slide, x + label_w + bw + 0.08, yy, val_w, row_h, [[(val, {"bold": True})]], size=size,
             anchor=MSO_ANCHOR.MIDDLE)


def stat(slide, x, y, w, value, label, color, vsize=40, lsize=13, lcolor=MUTED):
    text(slide, x, y, w, 0.7, [[(value, {"bold": True})]], size=vsize, color=color, font=HEAD)
    text(slide, x, y + 0.72, w, 0.6, label, size=lsize, color=lcolor)


def notes(slide, t):
    slide.notes_slide.notes_text_frame.text = t


# =====================================================================
# 1. Titre (≈ 15 s)
# =====================================================================
s = new_slide(INK)
text(s, 0.8, 0.9, 7.6, 0.4, "HACKATHON PICTORIA · ARCHIVES NATIONALES · DÉCEMBRE 2026", size=13, color=BEIGE)
text(s, 0.8, 1.45, 7.9, 2.9, [[("ÉMIGRÉS DE LA RÉVOLUTION", {"bold": True})],
                             [("& FICHIER CENTRAL", {"bold": True})],
                             [("DE LA SÛRETÉ", {"bold": True})]],
     size=34, color=WHITE, font=HEAD, space_after=2)
text(s, 0.8, 3.75, 7.2, 0.9, "Repérer les éphémères et extraire l'information de dossiers individuels numérisés",
     size=18, color="E6D8C0")
text(s, 0.8, 5.9, 7.6, 0.5, "NADIA · SELENE · LINHUI · QUENTIN · JONATHAN · MAUD", size=16, color=WHITE,
     name="Auteurs")
for i, (p, c, cap) in enumerate([
    (FIG / "classes/Emigres_Seine/police_generale_5.png", EMI, "Police générale, an VIII"),
    (FIG / "classes/Surete/tampon_5.png", SUR, "Sûreté nationale, 1938"),
]):
    cx, cy = 8.9 + i * 0.35, 0.9 + i * 3.0
    box(s, cx, cy, 3.6, 2.75, fill=WHITE, radius=0.05)
    picture(s, p, cx + 0.2, cy + 0.2, 3.2, 2.0)
    text(s, cx + 0.2, cy + 2.28, 3.2, 0.35, cap, size=12, color=c, align=PP_ALIGN.CENTER)
todo(s, 0.8, 6.65, 4.2, 0.45, "logos AN / PictorIA / Teklia")
notes(s, "(15 s) Présentation de l'équipe. Deux fonds des Archives nationales : les émigrés de la Révolution "
         "et le fichier central de la Sûreté. On les traite avec la même chaîne d'outils.")

# =====================================================================
# 2. La question (≈ 45 s)
# =====================================================================
s = content_slide(None, "Notre question")
box(s, 0.6, 1.6, 12.1, 1.45, fill=INK, radius=0.06)
text(s, 1.0, 1.6, 11.3, 1.45, [[("Que peut-on extraire de ces deux fonds qui intéresse l'historien, "
                                 "et que les outils d'aujourd'hui permettent d'obtenir de façon fiable ?",
                                 {"bold": True})]],
     size=24, color=WHITE, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
for x, h, d in [
    (0.6, "Intérêt historique",
     "Qui est visé, où et quand, quelle décision (radiation, expulsion), et les traces matérielles du contrôle : "
     "tampons, en-têtes, empreintes, photos."),
    (6.85, "Faisabilité, mesurée",
     "Les métadonnées des archivistes (noms, dates, pages de chaque dossier) servent de vérité terrain : "
     "on mesure ce qui marche, et ce qui échoue."),
]:
    text(s, x, 3.3, 5.85, 0.4, [[(h, {"bold": True})]], size=18, font=HEAD)
    text(s, x, 3.72, 5.85, 0.9, d, size=15, color=MUTED)
steps = [("01", "Explorer", "métadonnées, typologie des pages (Panoptic)"),
         ("02", "Détecter", "iconographies et marques (Arkindex, YOLO)"),
         ("03", "Lire", "HTR, puis LLM à sortie structurée")]
for i, (n, h, d) in enumerate(steps):
    x = 0.6 + i * 4.1
    box(s, x, 4.85, 3.8, 1.55, fill=TINT, radius=0.08)
    text(s, x + 0.3, 4.95, 1.0, 1.35, [[(n, {"bold": True})]], size=36, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 1.3, 5.05, 2.35, 1.3, [[(h, {"bold": True})], [(d, {"color": MUTED, "size": 14})]], size=19,
         font=HEAD, anchor=MSO_ANCHOR.MIDDLE, space_after=2)
w = tag(s, "ÉMIGRÉS", 0.6, 6.65, EMI)
w2 = tag(s, "SÛRETÉ", 0.6 + w + 0.2, 6.65, SUR)
text(s, 0.6 + w + w2 + 0.5, 6.63, 8, 0.4, "À chaque étape, les deux corpus sont mis en regard.", size=15,
     anchor=MSO_ANCHOR.MIDDLE)
notes(s, "(45 s) La question qui guide tout l'exposé : qu'est-ce qui, dans ces dossiers, a un intérêt historique, "
         "et qu'est-ce qu'on sait réellement en extraire ? Pour la faisabilité, on ne se contente pas d'impressions : "
         "les métadonnées des archivistes nous servent de vérité terrain. Trois étapes : explorer, détecter, lire. "
         "La conclusion répond à la question, case par case.")

# =====================================================================
# 3. Deux corpus (≈ 45 s)
# =====================================================================
s = content_slide(0, "Deux fonds, deux administrations, des métadonnées inégales")
for x, col, tint, lab, name, facts, big, big_lab, meta, icono, img in [
    (0.6, EMI, EMI_T, "ÉMIGRÉS", "Émigrés de la Révolution · F/7/4954/3, F/7/5618",
     ["Demandes de radiation de la liste des émigrés, main-levée de séquestre",
      "Révolution et Premier Empire · Bouches-du-Rhône et Seine · manuscrit"],
     f"2{NB}554 pages", f"Bouches-du-Rhône{NB}1{NB}321 · Seine{NB}1{NB}233",
     [f"89 dossiers · 105 personnes", "Un nom par personne, aucune date", "Seule la 1ʳᵉ page du dossier est donnée"],
     "Iconographie administrative : en-têtes et vignettes révolutionnaires, cachets, timbres", IMG_EMI_FULL),
    (6.85, SUR, SUR_T, "SÛRETÉ", "Fichier central de la Sûreté · 19940448",
     ["Dossiers individuels de surveillance, surtout d'étrangers, 1879 – 1942",
      "Un des « fonds de Moscou » : saisi en 1940, rendu en 1994 – 2001"],
     f"10{NB}537 pages", f"explorées dans Panoptic · 155{NB}000 vues décrites",
     [f"9{NB}985 dossiers · 10{NB}078 personnes", "Noms, variantes, surnoms, années",
      f"Noms en GA- : ≈{NB}1,7{NB}% des ~600{NB}000 dossiers"],
     "Iconographie normée : tampons datés, empreintes, photos d'identité", IMG_SUR_PAGE),
]:
    tag(s, lab, x, 1.55, col)
    text(s, x, 2.0, 5.9, 0.4, [[(name, {"bold": True})]], size=16)
    text(s, x, 2.4, 5.9, 0.8, facts, size=13, color=MUTED, space_after=2)
    text(s, x, 3.3, 2.6, 0.55, [[(big, {"bold": True})]], size=26, color=col, font=HEAD)
    text(s, x, 3.85, 2.55, 0.55, big_lab, size=12, color=MUTED)
    text(s, x, 4.5, 2.55, 0.35, [[("Métadonnées", {"bold": True})]], size=14, color=col)
    text(s, x, 4.85, 2.55, 1.2, meta, size=13, space_after=3)
    text(s, x, 6.2, 2.55, 0.85, icono, size=13, color=col)
    box(s, x + 2.75, 3.3, 3.15, 3.75, fill=tint, radius=0.04)
    picture(s, img, x + 2.85, 3.4, 2.95, 3.55)
notes(s, "(45 s) Émigrés : environ 2 500 pages manuscrites, deux départements, et des métadonnées pauvres : "
         "un nom, pas de date. Sûreté : un des « fonds de Moscou », saisi par les Allemands en 1940, emporté à Moscou, "
         "rendu à la France entre 1994 et 2001. Nos métadonnées couvrent près de 10 000 dossiers, les noms en GA-, "
         "avec des années : c'est une vraie vérité terrain. Des anomalies de cotes ont été relevées et signalées "
         "(annexe A1).")

# =====================================================================
# 4. Sûreté : chronologie tirée des seules métadonnées (≈ 50 s)
# =====================================================================
s = content_slide(0, "Sûreté : les métadonnées racontent déjà une histoire")
box(s, 0.6, 1.55, 7.7, 5.0, fill=WHITE, line=BEIGE, radius=0.03)
picture(s, IMG_CHRONO, 0.7, 1.6, 7.5, 4.9)
text(s, 0.6, 6.65, 7.7, 0.4, f"Année d'ouverture de 9{NB}969 dossiers datés, noms en GA-, 1890 – 1940.",
     size=12, color=MUTED)
for j, (v, l) in enumerate([
    (f"×{NB}6", f"dossiers ouverts : 225 en 1934, 1{NB}360 en 1939"),
    (f"17{NB}% → 34{NB}%", "part des dossiers au nom de GARCIA : 1925 – 1938, puis 1939 – 1940"),
    ("15 → 7", "pages par dossier (médiane) : dossiers ouverts en 1930 – 1934, puis en 1939"),
]):
    stat(s, 8.75, 1.55 + j * 1.45, 4.0, v, l, SUR, vsize=32, lsize=14, lcolor=INK)
text(s, 8.75, 5.95, 4.0, 1.1, [[("Hypothèses pour les historiens : ", {"bold": True}),
                                ("réfugiés espagnols de la Retirade, durcissement de la police des étrangers. "
                                 "Les dossiers récents ont aussi eu moins de temps pour s'épaissir.", {})]],
     size=13, color=MUTED)
notes(s, "(50 s) Avant même de lire une page, les métadonnées donnent une chronologie. Environ 200 dossiers ouverts "
         "par an jusqu'en 1934, puis une explosion : 1 360 en 1939. La part des GARCIA double en 1939 – 1940, ce qui "
         "évoque l'arrivée des républicains espagnols lors de la Retirade. Les dossiers sont aussi plus minces : "
         "un fichage de masse. Le fichier s'arrête net en 1940, quand il est saisi. Ce sont des hypothèses, à "
         "confronter aux historiens ; et un dossier ouvert en 1939 a eu moins de temps pour grossir.")

# =====================================================================
# 5. Panoptic : typologie des pages (≈ 45 s)
# =====================================================================
s = content_slide(0, "Panoptic : une typologie des pages, sans rien lire")
tag(s, "ÉMIGRÉS", 0.6, 1.55, EMI)
text(s, 0.6, 2.0, 5.9, 0.4, f"Bouches-du-Rhône · 1{NB}321 pages · DINOv3 + t-SNE", size=13, color=MUTED)
bars(s, [("Gros documents", 421), ("Tampons, en-têtes", 335), ("Petits documents", 203),
         ("Quasi blanches", 200), ("Impressions", 162)], 0.6, 2.45, 2.3, 2.8, 0.4, EMI, 421, size=13)
picture(s, FIG / "clustering/émigrés/en_tetes.png", 0.6, 4.6, 1.6, 1.55, align="left", border=BEIGE)
picture(s, FIG / "clustering/émigrés/images_avec_cachets.png", 2.35, 4.6, 1.5, 1.55, align="left", border=BEIGE)
text(s, 4.05, 4.6, 2.45, 1.6, [[("Un quart des pages ", {"bold": True}),
                                ("porte tampons ou en-têtes : c'est là qu'on cherche les éphémères.", {})]],
     size=14)
tag(s, "SÛRETÉ", 6.85, 1.55, SUR)
text(s, 6.85, 2.0, 5.9, 0.4, f"10{NB}537 pages · DINOv3 + PaCMAP", size=13, color=MUTED)
bars(s, [("Lettres, tampons, gribouillis", 1919), ("Entièrement manuscrit", 1874), ("Imprimé", 1164),
         ("Registres, PV", 1047), ("Documents remplis", 1022), ("Pages vierges", 889),
         ("Couverture (nom)", 880), ("Lettres imprimées", 707), ("Ministre de l'Intérieur", 594),
         ("Pages rouges", 441)], 6.85, 2.45, 2.6, 2.6, 0.36, SUR, 1919, size=13)
text(s, 6.85, 6.2, 5.9, 0.8, [[("Pages vierges, couvertures, pages rouges : ", {"bold": True}),
                               (f"2{NB}210 pages (21{NB}%) à écarter avant l'HTR.", {})]], size=14)
notes(s, "(45 s) Des embeddings visuels DINOv3, une projection, et Panoptic pour nommer les groupes. Côté émigrés, "
         "un quart des pages porte tampons ou en-têtes : c'est le vivier des éphémères. Côté Sûreté, dix types nets, "
         "dont 21 % de pages sans texte utile, qu'on peut écarter avant l'HTR. C'est déjà une réponse : la "
         "composition des dossiers s'obtient de façon fiable, sans rien lire.")

# =====================================================================
# 6. Annotation (≈ 40 s)
# =====================================================================
s = content_slide(1, "Annoter dans Arkindex : à chaque administration ses marques")
emi_items = [("En-tête", 43), ("Timbres fiscaux", 26), ("Tampon Police générale", 13),
             ("Tampon département de Paris", 4), ("Sceau espagnol", 2), ("Minute", 1)]
sur_items = [("Tampon dates", 144), ("Empreintes", 45), ("Tampon (4 variantes)", 29),
             ("Tampon Directeur général", 17), ("Timbre fiscal", 5), ("Photo d'identité", 1)]
for x, col, lab, sub, items, thumbs in [
    (0.6, EMI, "ÉMIGRÉS", "Seine · 80 pages · 89 zones", emi_items,
     ["Emigres_Seine/police_generale_5.png", "Emigres_Seine/emigres_timbres_fiscaux_1.png",
      "Emigres_Seine/en-tete_2.png", "Emigres_Seine/sceau_espagnol_1.png"]),
    (6.85, SUR, "SÛRETÉ", "Dossiers 1 à 20 · 111 pages · 241 zones", sur_items,
     ["Surete/dates_1.png", "Surete/empreintes_4.png", "Surete/tampon_5.png", "Surete/photos_1.png"]),
]:
    w = tag(s, lab, x, 1.55, col)
    text(s, x + w + 0.2, 1.55, 4, 0.36, sub, size=14, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
    bars(s, items, x, 2.05, 2.75, 2.5, 0.36, col, 144, size=13)
    for j, t in enumerate(thumbs):
        picture(s, FIG / "classes" / t, x + j * 1.5, 4.35, 1.35, 1.1, border=BEIGE)
box(s, 0.6, 5.75, 12.1, 1.3, fill=TINT, radius=0.06)
text(s, 0.9, 5.88, 11.6, 1.1, [
    [("Regrouper les classes proches ", {"bold": True}),
     ("(les 4 tampons de la Sûreté deviennent « Tampon ») : avec 1 à 15 exemples par classe, YOLO n'apprend pas.",
      {})],
    [("YOLO localise l'objet, puis un ", {}), ("clustering de similarité", {"bold": True}),
     (" sur les découpes retrouve la variante.", {})],
], size=15, space_after=6)
notes(s, "(40 s) 330 zones annotées dans Arkindex. Les classes reflètent chaque administration : Police générale "
         "de l'an VIII et timbres de la République d'un côté, tampons datés du Fichier central et empreintes de "
         "l'autre. Avec si peu d'exemples, on regroupe les variantes et on les retrouve ensuite par similarité. "
         "À vérifier : « Tampon département de Paris » = Paraphe département de la Seine (3) + Tampon (1).")

# =====================================================================
# 7. YOLO (≈ 50 s)
# =====================================================================
s = content_slide(1, "YOLO sur la Sûreté : un échec instructif")
text(s, 0.6, 1.55, 12.1, 0.4, [[("Seul run entraîné, lancé le 18/12 au matin sur les annotations d'alors : ",
                                  {"bold": True}),
                                 ("36 pages, 40 boîtes, 8 classes (YOLO26x, worker Arkindex).", {})]],
     size=14, color=MUTED)
cards = [
    (FIG / "yolo_decoupe_date_fond.jpg",
     "Une zone annotée (« 13 MAI 1937 ») exportée comme image sans boîte : on apprend au modèle qu'un tampon est du fond."),
    (IMG_YOLO_EMP, "Même chose pour une main d'empreintes digitales."),
    (FIG / "yolo_chemise_4dates_rien.jpg",
     "Une chemise de validation : 4 tampons date visibles, ni annotés, ni détectés."),
]
for i, (p, cap) in enumerate(cards):
    x = 0.6 + i * 4.1
    box(s, x, 2.05, 3.85, 2.45, fill=SUR_T, radius=0.04)
    picture(s, p, x + 0.15, 2.15, 3.55, 2.25)
    text(s, x, 4.6, 3.85, 0.85, cap, size=13)
for j, (v, l) in enumerate([(f"82{NB}%", "des images d'entraînement n'ont aucune boîte"),
                            ("0,2", "de rappel en validation : 1 classe trouvée sur 5"),
                            ("0,40", "de mAP50, mesuré sur 9 boîtes seulement")]):
    stat(s, 0.6 + j * 4.1, 5.45, 3.85, v, l, SUR, vsize=30, lsize=13)
text(s, 0.6, 6.7, 12.1, 0.4, [[("Le problème vient des données, pas du modèle : ", {"bold": True}),
                               ("export à corriger, annotation exhaustive, plus d'exemples par classe.", {})]],
     size=15)
notes(s, "(50 s) Un seul entraînement, sur l'état des annotations au matin du 18. Le modèle a reçu par erreur les "
         "zones annotées elles-mêmes comme images sans boîte : on lui a appris qu'un tampon est du fond. 82 % des "
         "images n'ont aucune boîte, le rappel reste bloqué à 0,2, et le mAP de 0,40 repose sur 9 boîtes. "
         "La troisième image montre une chemise de validation dont les 4 tampons ne sont même pas annotés. "
         "Le diagnostic complet est en annexe A2.")

# =====================================================================
# 8. Lire : la chaîne HTR + LLM (≈ 40 s)
# =====================================================================
s = content_slide(2, "Lire : HTR puis LLM à sortie structurée")
flow = [("Pages", "sans les pages vierges"), ("HTR", f"LightOn_3_4b · ≈{NB}2{NB}500 pages en 2{NB}h"),
        ("Texte brut", "par page"), ("LLM", f"Mistral Small ou Gemma 4 · JSON imposé · ≈{NB}2{NB}s / page"),
        ("Entités", "personnes, rôles, lieux, liens, type de pièce")]
for i, (h, d) in enumerate(flow):
    x = 0.6 + i * 2.5
    hl = i in (1, 3)
    box(s, x, 1.6, 2.1, 1.4, fill=INK if hl else TINT, radius=0.08)
    text(s, x + 0.12, 1.7, 1.86, 0.5, [[(h, {"bold": True})]], size=17, color=WHITE if hl else INK,
         align=PP_ALIGN.CENTER, font=HEAD)
    text(s, x + 0.12, 2.2, 1.86, 0.75, d, size=12, color="E6D8C0" if hl else MUTED, align=PP_ALIGN.CENTER)
    if i < len(flow) - 1:
        text(s, x + 2.1, 1.6, 0.4, 1.4, "→", size=22, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
             color=MUTED)
text(s, 0.6, 3.3, 5.3, 0.4, [[("Le parcours de l'HTR", {"bold": True})]], size=18, font=HEAD)
steps = [
    ("Kraken, modèle HTR-United", "sur Arkindex : rapide, mais lecture très bruitée"),
    ("LightOn sur Arkindex", "3 lancements le 17/12, échoués : trop lourd pour la plateforme"),
    ("LightOn_2_1b sur GPU personnel", "tourne, mais invente du texte (diapo suivante)"),
    ("LightOn_3_4b sur GPU personnel", "nettement meilleur : retenu"),
]
for j, (h, d) in enumerate(steps):
    y = 3.8 + j * 0.8
    box(s, 0.6, y + 0.08, 0.3, 0.3, fill=INK if j == 3 else BEIGE, shape=MSO_SHAPE.OVAL)
    text(s, 1.1, y, 4.8, 0.78, [[(h, {"bold": True})], d], size=14, space_after=0)
box(s, 6.2, 3.3, 6.5, 3.2, fill="12141A", radius=0.03)
picture(s, IMG_REACT, 6.3, 3.38, 6.3, 3.04)
text(s, 6.2, 6.6, 6.5, 0.45, "Interface de consultation : une fiche par page, avec personnes, lieux et liens "
                             "personne ↔ lieu.", size=13, color=MUTED)
notes(s, "(40 s) La chaîne : HTR, puis un LLM contraint par un schéma JSON. Kraken était trop bruité, LightOn trop "
         "lourd pour Arkindex : on l'a fait tourner sur un GPU personnel. Environ 2 500 pages en 2 heures. "
         "Mistral Small extrait une page en 2 secondes. Une petite interface React permet de parcourir le résultat.")

# =====================================================================
# 9. Un HTR qui invente (≈ 50 s)
# =====================================================================
s = content_slide(2, "Un HTR peut être sûr de lui… et inventer")
text(s, 0.6, 1.55, 12.1, 0.4, [[("LightOn_2_1b, dossier de ROUSSET Guillaume Baudille (Bouches-du-Rhône, n° 21713)",
                                  {"bold": True, "color": EMI})]], size=15)
box(s, 0.6, 2.0, 12.1, 1.15, fill="1E1E1E", radius=0.03)
picture(s, FIG / "mauvais_htr_departement_saucisse.png", 0.75, 2.1, 11.8, 0.95)
text(s, 0.6, 3.3, 6.2, 0.35, [[("Ce que l'HTR a écrit → ce qui est vraisemblablement écrit", {"bold": True})]],
     size=14, color=MUTED)
pairs = [("« 30 février au 3 »", "30 frimaire an 3 ?"),
         ("« District de Caracas »", "district de Carpentras ?"),
         ("« Dépt. de Saucisse »", "Vaucluse"),
         ("« Guillaume Bandile »", "Guillaume Baudille")]
for i, (a, b) in enumerate(pairs):
    y = 3.7 + i * 0.47
    box(s, 0.6, y, 6.2, 0.41, fill=TINT, radius=0.15)
    text(s, 0.8, y, 2.9, 0.41, [[(a, {"bold": True})]], size=14, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 3.7, y, 3.0, 0.41, "→  " + b, size=14, anchor=MSO_ANCHOR.MIDDLE)
box(s, 0.6, 5.7, 6.2, 1.35, fill=DARK, radius=0.06)
text(s, 0.85, 5.7, 5.75, 1.35, [[("Les mots rares sont remplacés par des mots courants : ", {"bold": True}),
                                 ("le calendrier républicain et la géographie de 1794 disparaissent en premier.", {})]],
     size=15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
box(s, 7.15, 3.3, 5.55, 1.95, fill=TINT, radius=0.06)
text(s, 7.4, 3.42, 5.1, 1.8, [
    [("LightOn_3_4b + Mistral, même dossier", {"bold": True})],
    [("arrêté de confirmation, page 068698 : ", {"color": MUTED}),
     ("« Guillaume Baudite Couffet, officier de santé, Lamotte, Vaucluse »", {"italic": True})],
    [("Le lieu est juste ; le nom reste déformé.", {})],
], size=14, space_after=5)
box(s, 7.15, 5.4, 5.55, 1.65, fill=TINT, radius=0.06)
text(s, 7.4, 5.5, 5.1, 1.5, [
    [("La confiance du modèle ne prouve rien", {"bold": True})],
    [("Kraken lit « BRETECTURE DE LISCRE » (Préfecture de l'Isère) avec 0,96 de confiance. "
      "Seul le contexte (nom, dates, lieux attendus) permet de vérifier.", {"color": MUTED})],
], size=14, space_after=5)
notes(s, "(50 s) LightOn_2_1b produit un texte fluide et faux. Mais les erreurs se décodent : « Saucisse », c'est "
         "le Vaucluse ; « Caracas », sans doute Carpentras ; « 30 février au 3 », sans doute le 30 frimaire an 3. "
         "L'HTR remplace les mots rares par des mots fréquents : ce sont justement les dates républicaines et les "
         "lieux de 1794 qui intéressent l'historien. La version 3 retrouve Lamotte dans le Vaucluse. Et la confiance "
         "affichée par un modèle ne dit rien de la justesse.")

# =====================================================================
# 10. Vérité terrain (≈ 50 s)
# =====================================================================
s = content_slide(2, "Face à la vérité terrain : Mistral retrouve mieux l'émigré")
text(s, 0.6, 1.55, 12.1, 0.7, [[("Vérité terrain : ", {"bold": True}),
                               ("le nom de l'émigré de chaque dossier, donné par les archivistes. "
                                "Le LLM le retrouve-t-il sur les pages de son dossier ?", {})]], size=15)
rows = [("Mistral Small · 211 pages", 50, 77), ("Gemma 4 · 86 pages", 38, 55),
        ("Mistral Small · 32 pages communes", 41, 81), ("Gemma 4 · 32 pages communes", 22, 53)]
bx, bw = 3.55, 3.6
for i, (lab, ex, tot) in enumerate(rows):
    y = 2.45 + i * 0.66 + (0.25 if i >= 2 else 0)
    text(s, 0.6, y, 2.85, 0.5, lab, size=14, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
    box(s, bx, y + 0.08, bw, 0.34, fill=TINT, radius=0.1)
    box(s, bx, y + 0.08, bw * tot / 100, 0.34, fill=BEIGE, radius=0.1)
    box(s, bx, y + 0.08, bw * ex / 100, 0.34, fill=DARK, radius=0.1)
    text(s, bx + bw + 0.12, y, 1.6, 0.5, [[(f"{tot}{NB}%", {"bold": True}), (f"  ({ex}{NB}% exact)", {"color": MUTED})]],
         size=13, anchor=MSO_ANCHOR.MIDDLE)
box(s, bx, 5.5, 0.25, 0.22, fill=DARK, radius=0.1)
text(s, bx + 0.32, 5.45, 1.6, 0.32, "nom exact", size=12, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
box(s, bx + 1.6, 5.5, 0.25, 0.22, fill=BEIGE, radius=0.1)
text(s, bx + 1.92, 5.45, 2.2, 0.32, "variante de lecture", size=12, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 5.95, 8.1, 1.1, [
    [("L'émigré est retrouvé dans les 16 dossiers traités par Mistral, dans 23 sur 25 par Gemma.", {})],
    [("Échantillons différents (Mistral : 16 dossiers consécutifs ; Gemma : 25 dossiers épars) : "
      "la comparaison équitable porte sur les 32 pages communes.", {"color": MUTED, "size": 13})],
], size=14, space_after=4)
box(s, 9.0, 2.35, 3.7, 4.7, fill=TINT, radius=0.06)
stat(s, 9.3, 2.55, 3.2, f"96{NB}%", "des personnes que Mistral marque « émigré » sont bien l'émigré du dossier "
                                   f"(rappel 79{NB}%)", DARK, vsize=34, lsize=13)
stat(s, 9.3, 4.55, 3.2, f"77{NB}%", "des pages ont un score Gemma ≥ 4,5 / 5, et le taux de réussite ne monte pas "
                                   "avec le score : l'autoévaluation ne sert à rien", SUR, vsize=34, lsize=13)
notes(s, "(50 s) Faute d'annotation entité par entité, la vérité terrain est le nom de l'émigré donné par les "
         "archivistes. Mistral le retrouve sur 77 % des pages, Gemma sur 55 % ; sur les 32 pages communes, 81 % contre "
         "53 %. La forme exacte n'est retrouvée qu'une fois sur deux : le reste, ce sont des variantes de lecture. "
         "Le rôle est bien compris : 96 % des personnes marquées « émigré » le sont vraiment. Le score de confiance "
         "de Gemma, lui, n'est pas discriminant.")

# =====================================================================
# 11. Les variantes de noms (≈ 40 s)
# =====================================================================
s = content_slide(2, "Les noms extraits révèlent les erreurs de lecture de l'HTR")
variants = [
    ("ROUSTY", "Nousty ×7 · Nosty · Boursy · Mousty · Ronty · Bousty"),
    ("ROUSSET", "Rouffet ×8 · Bousset ×4 · Couffet · Neustet · Noustre"),
    ("ROURE", "Loure · Nouré · Touré · More · Voutre"),
    ("ROULAN", "Noulau · Roulard · Roulon · Rolland · Roubaix"),
    ("Baudille", "Baudile · Baudite · Bodille · Baudela · Bampille"),
    ("Tarascon", "Tarascoun · Tarasccon · Tarascon-sur-Mer"),
]
text(s, 0.6, 1.55, 7.0, 0.4, [[("Vérité (métadonnées) → formes extraites", {"bold": True})]], size=16, color=MUTED)
for i, (v, f) in enumerate(variants):
    y = 2.05 + i * 0.66
    box(s, 0.6, y, 7.2, 0.56, fill=TINT, radius=0.12)
    text(s, 0.8, y, 1.7, 0.56, [[(v, {"bold": True})]], size=15, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.55, y, 5.15, 0.56, f, size=14, anchor=MSO_ANCHOR.MIDDLE)
text(s, 8.3, 1.55, 4.4, 0.4, [[("96 noms en « R » mal lus : initiale lue", {"bold": True})]], size=16, color=MUTED)
bars(s, [("R", 51, f"51{NB}%"), ("N", 21, f"21{NB}%"), ("B", 11, f"11{NB}%"), ("S", 4, f"4{NB}%"),
         ("C, M", 6, f"6{NB}%"), ("autres", 6, f"6{NB}%")], 8.3, 2.05, 0.9, 2.6, 0.42, DARK, 51, size=14)
text(s, 8.3, 4.7, 4.4, 1.2, [[("Le s long « ", {"bold": True}), ("ſ", {"bold": True, "font": HEAD}),
                             (" » ", {"bold": True}), ("est lu « ff » dans 12 noms en « ss » sur 42 "
                                                       "(ROUSSET → Rouffet).", {})]], size=14)
box(s, 0.6, 6.15, 12.1, 0.9, fill=DARK, radius=0.06)
text(s, 0.9, 6.15, 11.6, 0.9, [[("Correction : ", {"bold": True}),
                               ("rapprocher les noms des métadonnées du dossier, et les lieux d'un référentiel de "
                                "communes, plutôt que comparer à l'identique.", {})]],
     size=15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "(40 s) Les variantes ne sont pas aléatoires. Le R majuscule de l'écriture révolutionnaire est souvent lu N, "
         "B ou M : ROUSTY devient Nousty. Le s long donne des ff : ROUSSET devient Rouffet. Le LLM recopie fidèlement "
         "ces erreurs de l'HTR. Comme on connaît le nom attendu, on peut les corriger par rapprochement.")

# =====================================================================
# 12. Ce que disent 16 dossiers d'émigrés (≈ 50 s)
# =====================================================================
s = content_slide(2, "Ce que disent déjà 16 dossiers d'émigrés")
cols = [
    (0.6, 4.05, "Qui ? Des émigrés ordinaires", [
        ("Terre", 4), ("Négoce", 3), ("Santé", 2), ("Mer, armée", 2), ("Notaire, commis", 2),
        ("Clergé", 1), ("Ouvrier", 1), ("Inconnu", 1)], 4, 1.6, 1.85,
     "Aucune mention de noblesse. Profession de la personne marquée « émigré », par dossier."),
    (4.85, 4.05, "Où ? La basse Provence, pas l'exil", [
        ("Tarascon", 120), ("Marseille", 69), ("Nîmes", 45), ("Saint-Chamas", 34), ("Arles", 33),
        ("Lambesc", 22)], 120, 1.6, 1.85,
     f"Étranger : 5 mentions sur 565 (Gênes, Londres, Toscane). Les pièces parlent de la procédure en France."),
    (9.1, 3.6, "Quoi ? Les pièces d'un dossier", [
        ("Certificats", 31), ("Délibérations", 27), ("Correspondance", 26), ("Arrêtés", 21), ("Pétitions", 20),
        ("Couvertures", 36), ("Autres", 48)], 48, 1.65, 1.4,
     "Type de pièce donné par le LLM, sur 211 pages."),
]
for x, w, h, items, vmax, lw, bw, cap in cols:
    text(s, x, 1.55, w, 0.4, [[(h, {"bold": True})]], size=16, font=HEAD)
    bars(s, items, x, 2.05, lw, bw, 0.37, EMI, vmax, size=13, val_w=0.5)
    text(s, x, 5.2, w - 0.15, 1.0, cap, size=13, color=MUTED)
box(s, 0.6, 6.35, 12.1, 0.7, fill=TINT, radius=0.06)
text(s, 0.85, 6.35, 11.6, 0.7, [[("Extraction automatique, non relue : ", {"bold": True}),
                                 ("16 dossiers consécutifs (noms en ROU-) des Bouches-du-Rhône, "
                                  "des pistes à confronter à l'historiographie.", {})]],
     size=14, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "(50 s) Même imparfaite, l'extraction dit déjà quelque chose. Les émigrés de ces 16 dossiers ne sont pas des "
         "nobles : cultivateurs, négociants, officiers de santé, un notaire, un capitaine marin, des religieux. "
         "Les lieux dessinent la basse Provence, Tarascon en tête ; l'étranger est quasi absent, car ces pièces "
         "documentent la radiation en France, pas l'exil. Et le LLM reconnaît les pièces de la procédure : "
         "pétitions, certificats, délibérations, arrêtés. C'est un échantillon : des pistes, pas des conclusions.")

# =====================================================================
# 13. Réponse à la question (≈ 50 s)
# =====================================================================
s = content_slide(None, "Ce qu'on sait extraire aujourd'hui")
ST = {"fiable": (DARK, OFF, None), "à portée": (BEIGE, INK, None), "pas encore": (None, MUTED, MUTED)}
table = [
    ("Composition des dossiers", ("fiable", "5 familles visuelles, 7 types de pièces"),
     ("fiable", f"10 types ; 21{NB}% de pages à écarter")),
    ("Chronologie du fichage", ("pas encore", "pas de dates ; calendrier républicain mal lu"),
     ("fiable", "métadonnées seules : pic 1937 – 1940")),
    ("Qui est visé, et son rôle", ("fiable", f"77{NB}% des pages, 16 dossiers sur 16 ; rôle : 96{NB}%"),
     ("à portée", "non mesuré ; dactylographie plus favorable")),
    ("Lieux", ("à portée", "géographie cohérente, graphies à normaliser"),
     ("à portée", "non testé")),
    ("Iconographies et marques", ("à portée", "cluster tampons / en-têtes ; 89 zones annotées"),
     ("à portée", "clusters nets ; YOLO à réentraîner")),
    ("Parcours administratif du dossier", ("pas encore", "pas de tampons datés"),
     ("pas encore", "détecter puis lire les tampons datés")),
]
for x, col, lab in [(4.35, EMI, "ÉMIGRÉS"), (8.6, SUR, "SÛRETÉ")]:
    tag(s, lab, x, 1.55, col)
for i, (row, *cells) in enumerate(table):
    y = 2.05 + i * 0.66
    if i % 2 == 0:
        box(s, 0.5, y - 0.04, 12.3, 0.62, fill=TINT, radius=0.1)
    text(s, 0.6, y, 3.6, 0.54, [[(row, {"bold": True})]], size=15, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
    for x, (st, txt) in zip((4.35, 8.6), cells):
        fill, fg, line = ST[st]
        chip = box(s, x, y + 0.11, 1.15, 0.32, fill=fill, line=line, radius=0.5, lw=1)
        label_in(chip, st, fg, size=11)
        text(s, x + 1.27, y, 2.95, 0.54, txt, size=12, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 6.15, 12.1, 0.9, [
    [("Fiable aujourd'hui : ", {"bold": True}), ("ce qui ne demande pas de lire, ou ce qu'on peut confronter aux "
                                               "métadonnées. ", {}),
     ("À construire : ", {"bold": True}), ("tout ce qui dépend d'une lecture exacte (dates, lieux, tampons).", {})],
], size=15)
notes(s, "(50 s) Retour à la question. Ce qu'on obtient de façon fiable aujourd'hui : la composition des dossiers, "
         "la chronologie du fichage de la Sûreté à partir des métadonnées, et la personne visée par un dossier "
         "d'émigré, à condition de rapprocher les noms. Les lieux et les iconographies sont à portée. Le parcours "
         "administratif d'un dossier, qui intéresse beaucoup les historiens, demande encore de détecter et de lire "
         "les tampons datés.")

# =====================================================================
# 14. Et après ? (≈ 60 s) + Merci
# =====================================================================
s = new_slide(INK)
text(s, 0.6, 0.35, 12, 0.3, "CONCLUSION", size=12, color=BEIGE)
text(s, 0.6, 0.62, 12.1, 0.75, [[("Et après ?", {"bold": True})]], size=32, color=WHITE, font=HEAD)
pistes = [
    ("Dans la foulée", "quelques jours", [
        ("Rapprocher les noms et les lieux", " des métadonnées et d'un référentiel des communes : "
                                             "« Nousty » → ROUSTY, « Saucisse » → Vaucluse"),
        ("Réentraîner YOLO", " sur des pages seules, annotées à fond ; une classe « marque », puis un "
                             "clustering des découpes"),
        ("Lire la Sûreté", " : même chaîne sur les dossiers 1 à 20, mesurée face aux métadonnées"),
    ]),
    ("Un projet de recherche", "quelques mois", [
        ("Le parcours de chaque dossier", " : tampons datés lus, bureaux traversés, délais de traitement"),
        ("Tester l'hypothèse de 1939", " : nationalités et lieux de naissance lus dans les dossiers"),
        ("Une prosopographie des émigrés", " : familles, témoins, officiers municipaux, étapes datées de la "
                                           "radiation"),
    ]),
    ("Passer à l'échelle", "le fichier entier", [
        ("~600 000 dossiers, ≈ 9 millions de vues", " : environ 300 jours d'HTR sur un GPU, d'où le tri "
                                                     "Panoptic et une lecture ciblée"),
        ("Une confiance mesurée", " : 100 pages transcrites à la main, corrections des archivistes "
                                  "réinjectées dans Arkindex"),
        ("Rendre aux archives", " : anomalies de cotes, variantes de noms et dates dans les instruments de "
                                "recherche"),
    ]),
]
for i, (h, sub, items) in enumerate(pistes):
    x = 0.6 + i * 4.1
    box(s, x, 1.55, 3.85, 4.7, fill=CARD_DARK, radius=0.05)
    text(s, x + 0.3, 1.72, 3.3, 0.45, [[(h, {"bold": True})]], size=19, color=WHITE, font=HEAD)
    text(s, x + 0.3, 2.17, 3.3, 0.35, sub.upper(), size=11, color=BEIGE)
    text(s, x + 0.3, 2.65, 3.3, 3.6, [[(a, {"bold": True, "color": WHITE}), (b, {"color": "E6D8C0"})]
                                      for a, b in items], size=15.5, space_after=12)
text(s, 0.6, 6.45, 7.6, 0.8, "Ce qui ne demande pas de lire est déjà fiable ; le reste se construit en confrontant "
                             "les modèles aux métadonnées des archivistes.", size=15, color=BEIGE)
text(s, 8.4, 6.4, 4.3, 0.8, [[("Merci ! Questions ?", {"bold": True})]], size=32, color=WHITE, font=HEAD,
     align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "(60 s) Les pistes, de la plus proche à la plus ambitieuse. Dans la foulée : corriger les noms et les lieux "
         "par rapprochement, refaire le jeu YOLO, passer la chaîne de lecture sur la Sûreté. Comme projet de recherche : "
         "reconstituer le parcours administratif de chaque dossier grâce aux tampons datés, tester l'hypothèse des "
         "réfugiés espagnols, construire une prosopographie des émigrés. À l'échelle du fichier entier, environ "
         "600 000 dossiers : il faut trier avant de lire, mesurer la confiance sur une vraie vérité terrain, et "
         "rendre aux archivistes ce qu'on a trouvé. Merci.")

# =====================================================================
# ANNEXES (pour les questions, hors des 10 minutes)
# =====================================================================
# A1. Métadonnées et anomalies
s = content_slide(0, "Annexe A1 · Métadonnées : nettoyage et anomalies signalées")
flow = ["CSV d'origine", "JSON normalisé : nom, prénom, variantes, dates", "Page ↔ dossier",
        "Métadonnées de page dans Arkindex"]
x = 0.6
for i, f in enumerate(flow):
    w = [1.9, 4.1, 2.0, 3.3][i]
    box(s, x, 1.55, w, 0.55, fill=TINT, radius=0.2)
    text(s, x, 1.55, w, 0.55, f, size=14, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    x += w
    if i < len(flow) - 1:
        text(s, x, 1.55, 0.3, 0.55, "→", size=18, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, color=MUTED)
        x += 0.3
for x, col, tint, lab, stats, anomalies in [
    (0.6, EMI, EMI_T, "ÉMIGRÉS",
     [("89", "dossiers"), ("105", "personnes"), ("15", "pages par dossier (médiane, 2 à 344)")],
     ["CHAMPCENETZ (Seine, D21) : 1ʳᵉ image d'une autre série, absente", "SABATIER et SADE : même n° 21744",
      "ROUSSIN : sans numéro ni page de garde", "Trous de 8 et 10 images juste avant un dossier"]),
    (6.85, SUR, SUR_T, "SÛRETÉ",
     [(f"9{NB}985", "dossiers"), (f"10{NB}078", "personnes"), ("11", "vues par dossier (médiane, 1 à 453)")],
     ["16 dossiers sans date, 13 sans image", "2 notices concaténées, 3 lignes à deux dossiers",
      "79 dossiers à plusieurs personnes", "145 découpages nom / prénom à relire"]),
]:
    box(s, x, 2.45, 5.9, 4.6, fill=tint, radius=0.04)
    tag(s, lab, x + 0.3, 2.7, col)
    for j, (v, l) in enumerate(stats):
        stat(s, x + 0.3 + j * 1.85, 3.2, 1.75, v, l, col, vsize=30, lsize=13)
    text(s, x + 0.3, 4.75, 5.3, 0.35, [[("Anomalies signalées", {"bold": True})]], size=14, color=col)
    text(s, x + 0.3, 5.15, 5.3, 1.8, ["– " + a for a in anomalies], size=14, space_after=3)
notes(s, "Annexe. Le détail est dans version_longue.md, section Métadonnées.")

# A2. YOLO : diagnostic et réglages
s = content_slide(1, "Annexe A2 · YOLO : courbes et réglages à revoir")
box(s, 0.6, 1.55, 6.6, 3.4, fill=WHITE, line=BEIGE, radius=0.03)
picture(s, FIG / "yolo_surete_courbe_val.png", 0.7, 1.65, 6.4, 3.2)
text(s, 0.6, 5.1, 6.6, 1.9, [
    [("Lecture : ", {"bold": True}), ("le rappel reste à 0,2 (1 classe sur 5) ; le « meilleur » epoch (79) est un pic "
                                      "isolé sur 9 boîtes. Test : 2 boîtes d'une seule classe, mAP50 de 0,995 qui ne "
                                      "prouve rien.", {})],
    [("Données : ", {"bold": True}), ("196 images d'entraînement, dont 160 sans boîte ; classe "
                                      "« expulsion rectangle » absente de l'entraînement.", {})],
], size=13, space_after=6)
reglages = [("model", "yolo26x (59 M)", "yolo26s ou m"), ("batch", "1", "16 ou auto"), ("imgsz", "640", "1024 – 1280"),
            ("amp", "False", "True"), ("fliplr", "0,5", "0"), ("epochs / patience", "500 / 100", "150 / 40")]
text(s, 7.6, 1.55, 5.1, 0.4, [[("Réglages, une fois les données réparées", {"bold": True})]], size=15, font=HEAD)
for i, (k, a, b) in enumerate(reglages):
    y = 2.05 + i * 0.5
    if i % 2 == 0:
        box(s, 7.5, y, 5.25, 0.46, fill=TINT, radius=0.1)
    text(s, 7.65, y, 1.75, 0.46, [[(k, {"bold": True})]], size=13, anchor=MSO_ANCHOR.MIDDLE, font=MONO)
    text(s, 9.45, y, 1.6, 0.46, a, size=13, anchor=MSO_ANCHOR.MIDDLE, color=MUTED)
    text(s, 11.05, y, 1.65, 0.46, "→ " + b, size=13, anchor=MSO_ANCHOR.MIDDLE)
text(s, 7.6, 5.15, 5.1, 1.9, [
    [("Pourquoi : ", {"bold": True}), ("à 640 px, un tampon date ne fait plus qu'une trentaine de pixels ; un batch de 1 "
                                       "rend le gradient très bruité ; un tampon retourné n'existe pas dans les vraies "
                                       "pages.", {})],
], size=13)
notes(s, "Annexe. Détail dans notebooks/analyse_run_yolo_surete.ipynb et version_longue.md.")

# A3. Sortie structurée et limites
s = content_slide(2, "Annexe A3 · Une sortie structurée, et ses limites")
box(s, 0.6, 1.55, 6.0, 4.55, fill=INK, radius=0.04)
json_lines = ['{', '  "type_page": "petition",', '  "sujet": "Thérèse Infanton demande',
              '     la radiation de son époux', '     Henry Roulan [...]",', '  "personnes": [{',
              '    "nom": "Noulau", "prenom": "Henry",', '    "sexe": "H",',
              '    "profession": "ancien charretier",', '    "lieux": ["Saint-Chamas"],',
              '    "est_emigre": true', '  }, ...]', '}']
text(s, 0.85, 1.75, 5.6, 4.3, json_lines, size=14, color="F1E8D8", font=MONO, space_after=3)
text(s, 0.6, 6.25, 6.0, 0.8, [[("Mistral Small, page 068595 : ", {"bold": True}),
                              ("l'émigré est « Roulan » dans le sujet, « Noulau » dans la liste des personnes.", {})]],
     size=13)
lims = [
    ("Pas de position", "Les entités ne sont pas localisées sur l'image : il faudrait une analyse de mise en page "
                        "pour relier chaque entité à sa ligne."),
    ("Pas de dates d'acte", "Le schéma ne demande pas la date des pièces ; les dates républicaines devront être "
                            "converties."),
    ("Robustesse", "Mistral : 13 pages sur 224 sans sortie exploitable. Gemma : type de pièce vide sur 80 % des "
                   "pages."),
]
for j, (h, d) in enumerate(lims):
    y = 1.55 + j * 1.85
    box(s, 7.0, y, 5.7, 1.65, fill=TINT, radius=0.06)
    text(s, 7.3, y + 0.18, 5.2, 1.35, [[(h, {"bold": True})], [(d, {"color": MUTED})]], size=15, space_after=4)
notes(s, "Annexe. Détail dans notebooks/analyse_ner_llm_emigres.ipynb et version_longue.md.")

prs.save(OUT)
print(f"OK : {OUT} ({len(prs.slides)} diapos)")
