"""Turn the concept sheets in docs/GameConcept into the small files the game loads. The originals are only read.

    uv run --no-project --with pillow --with numpy python game/evo/art.py
"""

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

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


def fit(im: Image.Image, w: int, h: int, bottom: bool = False) -> Image.Image:
    k = min(w / im.width, h / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    cell = Image.new("RGBA", (w, h))
    cell.paste(im, ((w - im.width) // 2, h - im.height if bottom else (h - im.height) // 2))
    return cell


maps = {
    "ember": "Ember Foundry Lava Field", "gale": "Gale Skywind Research Platform", "venom": "Acid Jungle Greenhouse Arena",
    "boulder": "Purple crystal mine outpost-2", "tide": "Tide underwater coral lab field", "arena": "Lab-01",
}
for name, file in maps.items():
    save(Image.open(SRC / f"Maps/{file}.png").convert("RGB"), f"map-{name}", 84)

# V9 (2026-12-26): one 1536 x 256 sheet per unit, six 256 px cells looking left:
# 0 idle, 1 walk A, 2 walk B, 3 attack, 4 damaged, 5 die.
V9 = SRC / "Metal-EVO-V9-Sprites"
for path in sorted((V9 / "Characters").glob("*.png")):
    save(solid(Image.open(path), 24), f"bot-{path.stem.lower()}")
for tribe in TRIBES:
    for kind in ("Worker", "Soldier", "Queen", "Bonus"):
        save(solid(Image.open(V9 / f"Ants/{tribe.title()}{kind}.png"), 24), f"ant-{tribe}-{kind.lower()}")

# Grades (2026-12-27): the same six-cell sheets for High, Special and God; Normal is the V9 sheet above.
# God wears a separate static aura.
RARITY = SRC / "Metal-EVO-V9-Rarity-Animation"
for path in sorted((RARITY / "Characters").glob("*-*.png")):
    form, grade = path.stem.lower().split("-")
    save(solid(Image.open(path), 24), f"bot-{form}-{grade}")
save(Image.open(RARITY / "FX/divine-aura.png").convert("RGBA").resize((384, 384), Image.LANCZOS), "fx-aura", 88)

# Skill, ultimate and level-up card icons, one file each, 160 px.
for path in sorted((SRC / "Metal-EVO-V9-Skill-Card-Icons").glob("*.png")):
    save(solid(Image.open(path), 24).resize((160, 160), Image.LANCZOS), f"icon-{path.stem}", 88)

# Combat FX (2026-12-27): one sheet per skill, 256 px cells; ultimates come as 4 x 2 cells of 512 px and are
# halved. Their timing and the owner's character profiles go to config/fx.json.
FX = SRC / "Metal-EVO-V9-Combat-FX"
fx = json.loads((FX / "manifest.json").read_text(encoding="utf8"))
effects = {}
for e in fx["effects"]:
    im = Image.open(FX / e["sheet"]).convert("RGBA")
    if e["size"] != 256:
        im = im.resize((im.width * 256 // e["size"], im.height * 256 // e["size"]), Image.LANCZOS)
    save(im, f"fx-{e['id']}", 86)
    effects[e["id"]] = {k: e[k] for k in ("frames", "columns", "impactFrame", "fps", "anchor", "attach", "directional", "color")}
profiles = {p["character"].lower(): {k: p[k] for k in ("skill", "ultimate", "scale", "repeat", "staggerMs", "speedMultiplier", "shakePx")} for p in fx["profiles"]}
rarity = [{k: r[k] for k in ("fxScale", "extraParticles", "shakeMultiplier")} for r in fx["rarityModifiers"]]

# God Combat FX (2026-12-27): tier 5 forms in the God grade get their own basic attack, ultimate and a ground aura
# that loops. Same treatment: 256 px cells (ultimates come as 3 x 2 cells of 512 px and are halved).
# "scale" is the pack's suggested size of a cell against the character's size.
GODFX = SRC / "Metal-EVO-V9-God-Combat-FX"
gfx = json.loads((GODFX / "manifest.json").read_text(encoding="utf8"))
for e in gfx["effects"]:
    im = Image.open(GODFX / e["sheet"]).convert("RGBA")
    if e["size"] != 256:
        im = im.resize((im.width * 256 // e["size"], im.height * 256 // e["size"]), Image.LANCZOS)
    save(im, f"fx-{e['id']}", 86)
    effects[e["id"]] = {"frames": e["frameCount"], "impactFrame": e["impactFrame"] if e["impactFrame"] is not None else 0, "scale": e["suggestedWorldScale"], "name": e["name"],
                        "loop": e["loop"], **{k: e[k] for k in ("columns", "fps", "anchor", "attach", "directional")}, "color": "#ffd94a"}
god = {o["character"].lower(): {"attack": o["normalAttackFx"], "ultimate": o["ultimateFx"], "aura": o["auraFx"]} for o in gfx["overrides"]}
(ROOT / "game/evo/config/fx.json").write_text(json.dumps({"source": "Metal-EVO-V9-Combat-FX/manifest.json, Metal-EVO-V9-God-Combat-FX/manifest.json", "effects": effects, "profiles": profiles, "rarity": rarity, "god": god}, indent=1), encoding="utf8")

# The parts, 128 pixels each, seven to a row, in the order of ITEMS in data.ts.
names = re.findall(r'"(\w+)"', re.search(r"export const ITEMS = \[(.*?)\] as const", (ROOT / "game/evo/data.ts").read_text(encoding="utf8"), re.S)[1])
files = {p.stem.lower(): p for p in (SRC / "Metal-EVO-V9-Items").glob("*/*.png")}
sheet = Image.new("RGBA", (7 * 128, -(-len(names) // 7) * 128))
for i, n in enumerate(names):
    im = solid(Image.open(files[n.lower()]), 24)
    sheet.paste(fit(im.crop(im.getchannel("A").getbbox()), 120, 120), (i % 7 * 128 + 4, i // 7 * 128 + 4))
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
    # One picture to check the sheets by eye.
    look = Image.new("RGBA", (1536, 26 * 128), (70, 130, 150, 255))
    rows = [f"ant-{t}-{k}" for t in TRIBES for k in ("worker", "soldier", "queen", "bonus")] + ["bot-sprout", "bot-siegemane", "bot-abysscoil"]
    for i, n in enumerate(rows):
        look.alpha_composite(Image.open(OUT / f"{n}.webp").convert("RGBA").resize((768, 128)), (0, i * 128))
    look.alpha_composite(sheet, (800, 0))
    (ROOT / "runs/evo").mkdir(parents=True, exist_ok=True)
    look.convert("RGB").save(ROOT / "runs/evo/look.png")

# Mutant ants (2026-12-27, the owner's Danger Event): one sheet per element and class, 320 px cells halved to 256
# (0-1 idle, 2 wind-up, 3 impact, 4 follow-through, 5 recover; feet at 84% of the cell, not at the bottom).
# Class numbers and attack names go to config/mutant.json.
MUT = SRC / "Metal-EVO-V9-Mutant-Ant-Animation"
mut = json.loads((MUT / "manifest.json").read_text(encoding="utf8"))
for c in mut["characters"]:
    im = Image.open(MUT / c["sheet"]).convert("RGBA")
    save(im.resize((im.width * 256 // 320, 256), Image.LANCZOS), f"mutant-{c['element'].lower()}-{c['mutation'].lower()}", 86)
kinds = {m["id"].lower(): {k: m[k] for k in ("label", "role", "color", "renderScale", "hp", "atk", "def", "spd", "seconds")} for m in mut["mutations"]}
(ROOT / "game/evo/config/mutant.json").write_text(json.dumps({
    "source": "Metal-EVO-V9-Mutant-Ant-Animation/manifest.json", "pivot": mut["pivotNormalizedTopLeft"],
    "frameMs": mut["frameDurationsMs"], "kinds": kinds,
    "attacks": {f"{c['element'].lower()}-{c['mutation'].lower()}": c["attackFx"] for c in mut["characters"]},
}, indent=1), encoding="utf8")
