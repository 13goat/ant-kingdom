"""Turn the concept sheets in docs/GameConcept into the small files the game loads. The originals are only read.

    uv run --no-project --with pillow --with numpy --with scipy python game/evo/art.py
"""

import base64
import io
import re
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
CONCEPT = ROOT / "docs/GameConcept"
SRC = CONCEPT / "3Metal-EVO-Battle-Sprites"
OUT = ROOT / "game/evo/art"
OUT.mkdir(exist_ok=True)
TRIBES = ["ember", "gale", "venom", "boulder", "tide"]


def save(im: Image.Image, name: str, quality: int = 86) -> None:
    im.save(OUT / f"{name}.webp", quality=quality, method=6)


def solid(im: Image.Image, floor: int = 60) -> Image.Image:
    """Drop the faint coloured haze around cut-out art."""
    a = np.array(im.convert("RGBA"))
    a[a[..., 3] < floor] = 0
    return Image.fromarray(a)


def peel(im: Image.Image, rounds: int = 5) -> Image.Image:
    """Remove a pale halo: light grey pixels that touch the outside, layer by layer, until the dark outline."""
    a = np.array(im)
    for _ in range(rounds):
        rgb = a[..., :3].astype(int)
        pale = (rgb.min(-1) > 120) & (rgb.max(-1) - rgb.min(-1) < 45)
        edge = ndimage.binary_dilation(a[..., 3] == 0, iterations=1) & (a[..., 3] > 0)
        a[edge & pale] = 0
    return Image.fromarray(a)


def cut(path: Path, limit: int, holes: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Make the paper around the drawings transparent. Returns the picture and its separate pieces.
    holes: ants also have paper between their legs and antennae; pick() clears it, but leaves wings alone."""
    rgb = np.array(Image.open(path).convert("RGB")).astype(int)
    paper = ndimage.median_filter(rgb[::8, ::8], size=(25, 25, 1)).repeat(8, 0).repeat(8, 1)[: rgb.shape[0], : rgb.shape[1]]
    corner = np.median(rgb[:12].reshape(-1, 3), 0)
    far = np.minimum(np.abs(rgb - corner).max(-1), np.abs(rgb - paper).max(-1) + 12)
    groups, _ = ndimage.label(far < limit)
    outside = np.unique(np.concatenate([groups[0], groups[-1], groups[:, 0], groups[:, -1]]))
    ink = ~np.isin(groups, outside[outside > 0])
    pieces, _ = ndimage.label(ink)
    rgba = np.dstack([rgb, np.where(ink, 255, 0)]).astype(np.uint8)
    if holes:
        ids, sizes = np.unique(groups, return_counts=True)
        inner = np.isin(groups, ids[(sizes > 450) & (ids > 0)]) & ink
        rgba[inner, 3] = 254  # marked: paper inside an outline
    return rgba, pieces


def pick(rgba: np.ndarray, pieces: np.ndarray, box: tuple[int, int, int, int], loop: float = 0.36) -> Image.Image:
    """The biggest piece in the box, alone. loop: how far down the paper inside the antennae may reach."""
    x, y, X, Y = box
    ids, counts = np.unique(pieces[y:Y, x:X], return_counts=True)
    keep = ids[ids > 0][np.argmax(counts[ids > 0])]
    window = ndimage.find_objects((pieces == keep).astype(int))[0]
    out = rgba[window].copy()
    out[pieces[window] != keep] = 0
    h, w = out.shape[:2]
    holes, _ = ndimage.label(out[..., 3] == 254)
    for i, where in enumerate(ndimage.find_objects(holes), 1):
        cy, cx = (where[0].start + where[0].stop) / 2 / h, (where[1].start + where[1].stop) / 2 / w
        if cy > 0.62 or (cx < 0.4 and cy < loop):
            out[ndimage.binary_dilation(holes == i) & (out[..., :3].min(-1) > 110)] = 0
    out[out[..., 3] == 254, 3] = 255
    return Image.fromarray(out)


def fit(im: Image.Image, w: int, h: int, bottom: bool = False) -> Image.Image:
    k = min(w / im.width, h / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    cell = Image.new("RGBA", (w, h))
    cell.paste(im, ((w - im.width) // 2, h - im.height if bottom else (h - im.height) // 2))
    return cell


def embedded(name: str) -> list[Image.Image]:
    """The pictures inside the concept pages (some exist cut out only there)."""
    text = (CONCEPT / f"2GamePlay/Metal-EVO-{name}.html").read_text(encoding="utf8")
    return [Image.open(io.BytesIO(base64.b64decode(m))) for m in re.findall(r"iVBORw0KGgo[A-Za-z0-9+/=]+", text)]


maps = {
    "ember": "Ember Foundry Lava Field", "gale": "Gale Skywind Research Platform", "venom": "Acid Jungle Greenhouse Arena",
    "boulder": "Purple crystal mine outpost-2", "tide": "Tide underwater coral lab field", "arena": "Lab-01",
}
for name, file in maps.items():
    save(Image.open(SRC / f"Maps/{file}.png").convert("RGB"), f"map-{name}", 84)

for path in sorted((SRC / "Animate").glob("*.png")):
    sheet = solid(Image.open(path))
    if path.stem in ("Blazefang", "Finbit", "Jetgriff", "Mortoad"):
        sheet = peel(sheet)
    save(sheet, f"bot-{path.stem.lower()}")

fields, battle = embedded("Fields"), embedded("Battle")
workers = Image.new("RGBA", (3 * 220, 5 * 134))
for t, tribe in enumerate(TRIBES):
    for f in range(3):
        special = tribe in ("venom", "boulder")
        x, y, w, h = ([0, 501, 1001][f], 108 + (t - 2) * 447, 500, 342) if special else ([44, 523, 1002][f], 55 + [0, 1, 0, 0, 2][t] * 310, 440, 265)
        crop = solid(fields[7 if special else 1].crop((x, y, x + w, y + h)))
        box = crop.getchannel("A").getbbox()
        workers.paste(fit(crop.crop(box), 220, 134, bottom=True), (f * 220, t * 134))
save(workers, "workers")

rgba, pieces = cut(SRC / "Ant/Ant-Roster.png", 34, holes=True)
rows = [(60, 205), (250, 400), (450, 590), (640, 780), (825, 980)]
for t, (y, Y) in enumerate(rows):
    save(fit(pick(rgba, pieces, (520, y, 880, Y), 0.0 if TRIBES[t] == "venom" else 0.36), 640, 300, bottom=True), f"soldier-{TRIBES[t]}")
    save(fit(pick(rgba, pieces, (1050, y, 1440, Y)), 760, 320, bottom=True), f"queen-{TRIBES[t]}")

rgba, pieces = cut(SRC / "Ant/Ant-Bonus/Metal Evo Ant Loot Couriers.png", 34, holes=True)
carriers = Image.new("RGBA", (5 * 260, 240))
for t, (x, y) in enumerate([(120, 80), (610, 80), (1120, 80), (270, 560), (880, 560)]):
    carriers.paste(fit(pick(rgba, pieces, (x, y, x + 330, y + 320), 0.6), 260, 240, bottom=True), (t * 260, 0))
save(carriers, "carriers")

# 35 items, 128 pixels each, in the order of ITEMS in data.ts
icons: list[Image.Image] = []
A = SRC / "Assets"
for file, cols, centres in (
    ("Metal EVO Seed and Gear Atlas-2.png", 2, [170, 475, 790, 1095, 1385]),
    ("Metal EVO Mechanical Heart Sprite Atlas-3.png", 2, [158, 455, 755, 1060, 1365]),
    ("Metal EVO_ Hearts, Weapons, and Signature Parts-1.png", 3, [175, 475, 770, 1065, 1350]),
):
    rgba, pieces = cut(A / file, 26)
    for cy in centres:
        for c in range(cols):
            cx = [[270, 750], [175, 520, 850]][cols - 2][c]
            icons.append(fit(pick(rgba, pieces, (cx - 110, cy - 80, cx + 110, cy + 80)), 124, 124))
sheet = Image.new("RGBA", (7 * 128, 5 * 128))
for i, im in enumerate(icons):
    sheet.paste(im, (i % 7 * 128 + 2, i // 7 * 128 + 2))
save(sheet, "items", 90)

gui = SRC / "GUI/GUI-Map-Selection"
for path in [*gui.glob("Map/*.png"), *gui.glob("HUD/*.png"), *gui.glob("Controls/*.png")]:
    im = solid(Image.open(path), 110)
    k = 0.8 if path.parent.name == "Map" else 0.6
    save(im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS), f"ui-{path.stem.lower()}", 88)
atlas = solid(Image.open(SRC / "GUI/GUI-Atlas.png"), 200)
for name, x in (("attack", 122), ("guard", 455), ("skill", 786)):
    save(atlas.crop((x, 532, x + 304, 714)), f"ui-card-{name}", 88)

total = sum(p.stat().st_size for p in OUT.glob("*.webp"))
print(len(list(OUT.glob("*.webp"))), "files", round(total / 1e6, 1), "MB")

if __name__ == "__main__":
    # One picture to check the cutting by eye.
    look = Image.new("RGBA", (1800, 1500), (70, 130, 150, 255))
    for t, tribe in enumerate(TRIBES):
        for x, kind, w in ((0, "soldier", 420), (430, "queen", 500)):
            im = Image.open(OUT / f"{kind}-{tribe}.webp").convert("RGBA")
            im.thumbnail((w, 200))
            look.alpha_composite(im, (x, t * 200))
    look.alpha_composite(sheet, (940, 0))
    look.alpha_composite(workers.resize((495, 502)), (0, 1000))
    look.alpha_composite(carriers.resize((1200, 221)), (560, 660))
    for i, n in enumerate(("bot-blazefang", "bot-jetgriff", "bot-mortoad", "bot-finbit")):
        look.alpha_composite(Image.open(OUT / f"{n}.webp").convert("RGBA").resize((900, 150)), (560, 890 + i * 150))
    (ROOT / "runs/evo").mkdir(parents=True, exist_ok=True)
    look.convert("RGB").save(ROOT / "runs/evo/look.png")
