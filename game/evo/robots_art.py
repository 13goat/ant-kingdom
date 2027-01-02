"""The robots of Metal EVO: Tactics (ADR 0034) for the wiki, from the owner's R35 sprite packs. The originals are only read.

Writes docs/wiki/robots/<id>-<grade>.webp (six 256 px cells, looking left) and game/evo/config/robots.json.

    uv run --no-project --with pillow python game/evo/robots_art.py

Sheets that are newer than their original are kept; add --all to make every sheet again (about 2 minutes).
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs/GameConcept/5Metal-Character"
OUT = ROOT / "docs/wiki/robots"
GRADES = {"normal": "Normal", "high": "High", "premium": "Premium", "god": "GOD"}
CELL = 256


def convert(job: tuple[Path, Path]) -> None:
    src, to = job
    im = Image.open(src)
    assert im.mode == "RGBA" and im.size == (6 * CELL, CELL), f"{src}: {im.mode} {im.size}"
    for i in range(6):
        assert im.crop((i * CELL, 0, (i + 1) * CELL, CELL)).getchannel("A").getbbox(), f"{src}: cell {i} is empty"
    im.save(to, quality=86, method=6)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    jobs, robots, shared = [], {}, None
    for grade, folder in GRADES.items():
        pack = SRC / f"Metal-EVO-R35-{folder}-Transparent-SpriteSheets"
        m = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
        facts = {"cell": m["frameSize"][0], "poses": m["frameOrder"], "feet": m["pivotPixelsTopLeft"], "facing": m["facing"]}
        assert shared in (None, facts), f"{folder} differs from the other packs: {facts}"
        shared = facts
        for f in m["forms"]:
            assert [x["rect"] for x in f["frames"]] == [[i * CELL, 0, CELL, CELL] for i in range(6)], f"{folder} {f['id']}: cells"
            robots.setdefault(f["id"], []).append(grade)
            jobs.append((pack / f["sheet"], OUT / f"{f['id']}-{grade}.webp"))
    todo = [(a, b) for a, b in jobs if "--all" in sys.argv or not b.exists() or b.stat().st_mtime < a.stat().st_mtime]
    if todo:
        with ProcessPoolExecutor(6) as pool:
            list(pool.map(convert, todo))
    size = sum(b.stat().st_size for _, b in jobs)
    config = {"source": "docs/GameConcept/5Metal-Character", "pack": "R35", **shared, "robots": dict(sorted(robots.items()))}
    (ROOT / "game/evo/config/robots.json").write_text(json.dumps(config, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(robots)} robots, {len(jobs)} sheets ({len(todo)} made now), {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
