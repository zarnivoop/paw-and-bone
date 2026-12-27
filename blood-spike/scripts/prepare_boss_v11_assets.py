#!/usr/bin/env python3
"""Compose the v0.11.0 boss sheets from the free source packs.

Sources (retained in the workspace for provenance):
  art-research/boss-packs/pixelwright-fantasy-creatures-free/fantasy-creatures/
      Pixelwright Fantasy Creatures v2.0 (free commercial; no resale; non-AI)
  art-research/boss-packs/tiny-tileset-boss-pack-lite/
      Tiny Tileset Boss Pack LITE — King Slime (free commercial; non-AI)

Pixelwright v2.0 ships one PNG per animation with variable row wrapping. The
game renderer wants one sheet per creature with four direction rows
(down, left, right, up) and idle/walk/attack blocks. This script crops the
blocks into that layout, copies the King Slime sheet, refreshes enemies.json
for kinds 8-13, and copies the matching licence files.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PIXELWRIGHT = ROOT / "art-research/boss-packs/pixelwright-fantasy-creatures-free/fantasy-creatures/creatures"
TINY = ROOT / "art-research/boss-packs/tiny-tileset-boss-pack-lite"
OUT = ROOT / "blood-spike/web/assets/enemies/pw"
ENEMIES_JSON = ROOT / "blood-spike/web/assets/enemies/enemies.json"
LICENCE_SRC = ROOT / "art-research/boss-packs/licenses-to-add"
LICENCE_OUT = ROOT / "blood-spike/web/assets/LICENSES"

DIRS = ["down", "left", "right", "up"]
BLOCKS = [("idle", 0), ("walk", 4), ("attack", 8)]
DIR_ROW_OFFSET = {name: i for i, name in enumerate(DIRS)}


def compose_pixelwright(creature: str) -> dict:
    meta = json.loads((PIXELWRIGHT / creature / f"{creature}.json").read_text())
    fw, fh = int(meta["frame_width"]), int(meta["frame_height"])
    columns = 16
    sheet = Image.new("RGBA", (columns * fw, 12 * fh), (0, 0, 0, 0))
    animations = {}
    for anim, base_row in BLOCKS:
        spec = meta["animations"][anim]
        src = Image.open(PIXELWRIGHT / creature / spec["image"]).convert("RGBA")
        frames = int(spec["frames"])
        source_columns = int(spec["columns"])
        for direction in DIRS:
            first_row = int(spec["first_row"][direction])
            out_row = base_row + DIR_ROW_OFFSET[direction]
            for k in range(frames):
                src_row = first_row + k // source_columns
                src_col = k % source_columns
                frame = src.crop((src_col * fw, src_row * fh, (src_col + 1) * fw, (src_row + 1) * fh))
                sheet.paste(frame, (k * fw, out_row * fh))
        animations[anim] = {
            "rows": {d: base_row + DIR_ROW_OFFSET[d] for d in DIRS},
            "frames": frames,
            "fps": int(spec["fps"]),
        }
    out_path = OUT / f"{creature}.png"
    sheet.save(out_path, optimize=True)
    # Visible top of the idle/down frames above the ground pivot, so in-world
    # bars can sit just above the artwork instead of the transparent frame top.
    idle = animations["idle"]
    min_y = fh
    for k in range(idle["frames"]):
        box = sheet.crop((k * fw, idle["rows"]["down"] * fh, (k + 1) * fw, (idle["rows"]["down"] + 1) * fh)).getbbox()
        if box:
            min_y = min(min_y, box[1])
    bar_gap = int(meta["pivot"][1]) - min_y
    print(f"  {creature:11s} {fw}x{fh}  pivot {meta['pivot']}  barGap {bar_gap}  -> {out_path.name}  {out_path.stat().st_size:,} bytes")
    return {"frameW": fw, "frameH": fh, "pivot": list(meta["pivot"]), "barGap": bar_gap, "animations": animations}


def king_slime_meta() -> dict:
    """Tiny Tileset rows are down, up, right, left (remapped to our layout)."""
    rows = {
        "idle": {"down": 0, "left": 3, "right": 2, "up": 1},
        "walk": {"down": 4, "left": 7, "right": 6, "up": 5},
        "attack": {"down": 8, "left": 11, "right": 10, "up": 9},
        "attack2": {"down": 12, "left": 15, "right": 14, "up": 13},
        "hurt": {"down": 16, "left": 19, "right": 18, "up": 17},
        "death": {"down": 20, "left": 23, "right": 22, "up": 21},
    }
    src = TINY / "spritesheets/king_slime.png"
    dst = OUT / "king_slime.png"
    shutil.copyfile(src, dst)
    print(f"  {'king_slime':11s} 64x64  pivot [32, 60]  -> {dst.name}  {dst.stat().st_size:,} bytes")
    return {
        "name": "King Slime",
        "type": "pw",
        "img": "assets/enemies/pw/king_slime.png",
        "frameW": 64,
        "frameH": 64,
        "pivot": [32, 60],
        "barGap": 26,
        "animations": {
            "idle": {"rows": rows["idle"], "frames": 6, "fps": 7},
            "walk": {"rows": rows["walk"], "frames": 6, "fps": 8},
            "attack": {"rows": rows["attack"], "frames": 6, "fps": 9},
            "hurt": {"rows": rows["hurt"], "frames": 3, "fps": 12},
            "death": {"rows": rows["death"], "frames": 9, "fps": 11},
        },
        # Phase 2 uses the second attack animation (Slime Spit) and grows a touch.
        "forms": [
            None,
            {
                "scale": 1.12,
                "animations": {
                    "attack": {"rows": rows["attack2"], "frames": 6, "fps": 9},
                },
            },
        ],
    }


def base_entry(name: str, img: str, composed: dict) -> dict:
    return {
        "name": name,
        "type": "pw",
        "img": f"assets/enemies/pw/{img}",
        **composed,
    }


def form_entry(img: str, composed: dict, scale: float = 1.0) -> dict:
    entry = {
        "img": f"assets/enemies/pw/{img}",
        **composed,
    }
    if scale != 1.0:
        entry["scale"] = scale
    return entry


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    print("Composing Pixelwright Fantasy Creatures v2.0 sheets:")
    sheets = {
        name: compose_pixelwright(name)
        for name in ["kitsune", "wisp", "basilisk", "wyrm", "owlbear", "hellhound", "griffin", "dire_bat", "phoenix", "slime"]
    }
    print("Copying Tiny Tileset Boss Pack LITE:")
    king = king_slime_meta()

    meta = json.loads(ENEMIES_JSON.read_text())
    meta["8"] = base_entry("Slime", "slime.png", sheets["slime"])

    kitsune = base_entry("Kitsune", "kitsune.png", sheets["kitsune"])
    kitsune["forms"] = [None, form_entry("wisp.png", sheets["wisp"], 1.35)]
    meta["9"] = kitsune

    basilisk = base_entry("Basilisk", "basilisk.png", sheets["basilisk"])
    basilisk["forms"] = [None, form_entry("wyrm.png", sheets["wyrm"])]
    meta["10"] = basilisk

    owlbear = base_entry("Owlbear", "owlbear.png", sheets["owlbear"])
    owlbear["forms"] = [None, form_entry("hellhound.png", sheets["hellhound"])]
    meta["11"] = owlbear

    griffin = base_entry("Griffin", "griffin.png", sheets["griffin"])
    griffin["forms"] = [None, form_entry("dire_bat.png", sheets["dire_bat"], 1.5), form_entry("phoenix.png", sheets["phoenix"])]
    meta["12"] = griffin
    meta["13"] = king

    ENEMIES_JSON.write_text(json.dumps(meta, indent=2) + "\n")

    for src_name, dst_name in [
        ("Pixelwright-FantasyCreatures.txt", "Pixelwright-FantasyCreatures.txt"),
        ("TinyTileset-BossPack-LITE.txt", "TinyTileset-BossPack-LITE.txt"),
    ]:
        shutil.copyfile(LICENCE_SRC / src_name, LICENCE_OUT / dst_name)
    # The old Pixelwright-free.txt described a different pack (Top-Down Animals);
    # every Pixelwright sprite we ship is Fantasy Creatures.
    old = LICENCE_OUT / "Pixelwright-free.txt"
    if old.exists():
        old.unlink()

    print(f"Updated {ENEMIES_JSON.relative_to(ROOT)} for kinds 8-13.")
    print("Copied licences: Pixelwright-FantasyCreatures.txt, TinyTileset-BossPack-LITE.txt; removed stale Pixelwright-free.txt.")


if __name__ == "__main__":
    main()
