#!/usr/bin/env python3
"""Prepare the Paw & Bone (v0.2) runtime assets from the selected CC0/free packs."""
from pathlib import Path
import json
import shutil

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "assets"
NINJA = ROOT.parent / ".work" / "ninja" / "pack" / "Ninja Adventure - Asset Pack"
R72 = ROOT.parent / ".work" / "0x72" / "0x72_DungeonTilesetII_v1.7" / "frames"
PW = ROOT.parent / "art-research" / "complement" / "enemies" / "_work" / "pixelwright" / "fantasy-creatures" / "creatures"


def copy(src: Path, dest: str) -> None:
    target = OUT / dest
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, target)
    print("copied", dest)


def hero_faces() -> None:
    faces = {
        "whiskers": "Cat/Faceset.png",
        "marmalade": "CatOrange/Faceset.png",
        "biscuit": "Dog/Faceset.png",
        "mochi": "Dog2/Faceset.png",
    }
    for name, rel in faces.items():
        copy(NINJA / "Actor" / "Animal" / rel, f"heroes/{name}-face.png")


def build_0x72() -> None:
    kinds = {
        "goblin": "goblin",
        "imp": "imp",
        "skelet": "skelet",
        "chort": "chort",
        "orc_warrior": "orc_warrior",
        "orc_shaman": "orc_shaman",
        "necromancer": "necromancer",
    }
    for key, prefix in kinds.items():
        idle = sorted(R72.glob(f"{prefix}_idle_anim_f*.png"))
        run = sorted(R72.glob(f"{prefix}_run_anim_f*.png"))
        if not idle and not run:
            idle = sorted(R72.glob(f"{prefix}_anim_f*.png"))
            run = idle
        frames = idle + run
        cell_w = max(Image.open(f).width for f in frames)
        cell_h = max(Image.open(f).height for f in frames)
        sheet = Image.new("RGBA", (cell_w * 4, cell_h * 2), (0, 0, 0, 0))
        for col, f in enumerate(idle[:4]):
            im = Image.open(f).convert("RGBA")
            sheet.alpha_composite(im, (col * cell_w + (cell_w - im.width) // 2, cell_h - im.height))
        for col, f in enumerate(run[:4]):
            im = Image.open(f).convert("RGBA")
            sheet.alpha_composite(im, (col * cell_w + (cell_w - im.width) // 2, cell_h + cell_h - im.height))
        target = OUT / "enemies" / "0x72" / f"{key}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(target)
        print("built", target.relative_to(OUT), sheet.size)


def build_pixelwright() -> dict:
    kinds = {
        "slime": ("Slime", 8),
        "kitsune": ("Kitsune", 9),
        "basilisk": ("Basilisk", 10),
        "owlbear": ("Owlbear", 11),
        "griffin": ("Griffin", 12),
    }
    meta = {}
    for key, (name, kind_id) in kinds.items():
        src = PW / key / "sheet.png"
        copy(src, f"enemies/pw/{key}.png")
        data = json.loads((PW / key / "sheet.json").read_text())
        anims = {}
        for anim in ("idle", "walk", "attack", "hurt", "death"):
            if anim not in data["animations"]:
                continue
            a = data["animations"][anim]
            anims[anim] = {
                "rows": a["rows"],
                "frames": a["frames"],
                "fps": a["fps"],
            }
        meta[str(kind_id)] = {
            "name": name,
            "type": "pw",
            "img": f"assets/enemies/pw/{key}.png",
            "frameW": data["frame_width"],
            "frameH": data["frame_height"],
            "pivot": data["pivot"],
            "animations": anims,
        }
    return meta


def weapon_icons() -> None:
    icons = {
        1: "Bow/Sprite.png",
        2: "MagicWand/Sprite.png",
        3: "Bone/Sprite.png",
        4: "Stick/Sprite.png",
        5: "Hammer/Sprite.png",
        6: "Fork/Sprite.png",
        7: "Club/Sprite.png",
        8: "Book/Sprite.png",
        9: "Fishing Rod/Sprite.png",
        10: "Bone/Sprite.png",
    }
    for wid, rel in icons.items():
        src = NINJA / "Items" / "WeaponCharacter" / rel
        if src.exists():
            copy(src, f"weapons/w{wid}.png")


def main() -> None:
    hero_faces()
    build_0x72()
    meta = build_pixelwright()
    weapon_icons()
    # 0x72 metadata is deterministic from the selected frames.
    cells = {
        name: Image.open(OUT / "enemies" / "0x72" / f"{name}.png").size
        for name in ("goblin", "imp", "skelet", "chort", "orc_warrior", "orc_shaman", "necromancer")
    }
    zero = {}
    names = {1: "Goblin", 2: "Imp", 3: "Skeleton", 4: "Chort", 5: "Orc Warrior", 6: "Orc Shaman", 7: "Necromancer"}
    for i, key in enumerate(("goblin", "imp", "skelet", "chort", "orc_warrior", "orc_shaman", "necromancer"), start=1):
        w, h = cells[key]
        zero[str(i)] = {
            "name": names[i],
            "type": "0x72",
            "img": f"assets/enemies/0x72/{key}.png",
            "cellW": w // 4,
            "cellH": h // 2,
            "idleRow": 0,
            "runRow": 1,
            "frames": 4,
        }
    all_meta = {**zero, **meta}
    target = OUT / "enemies" / "enemies.json"
    target.write_text(json.dumps(all_meta, indent=2) + "\n")
    print("wrote", target.relative_to(OUT))

    copy(R72 / "crate.png", "enemies/crate.png")

    for src, dest in [
        (NINJA / "LICENSE.txt", "LICENSES/NinjaAdventure-CC0.txt"),
        (R72.parent / "README", "LICENSES/0x72-README.txt"),
        (ROOT.parent / "art-research/complement/terrain/extracted/Pixel_Crawler_-_Free_Pack__Exterior_0.1_/Pixel Crawler - Free Pack/Terms.txt", "LICENSES/PixelCrawler-terms.txt"),
        (PW.parent / "LICENSE.txt", "LICENSES/Pixelwright-free.txt"),
    ]:
        if src.exists():
            copy(src, dest)
        else:
            print("license missing:", src)

    note = OUT / "LICENSES" / "8bitAdventure-CC0.txt"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(
        "Chequered Ink - 8-bit Adventure Pack\n"
        "https://ci.itch.io/8-bit-adventure-pack\n"
        "CC0 1.0 Universal; no attribution required. The creator page states\n"
        "\"No generative AI was used\". License verified 26 Dec 2026.\n"
    )


if __name__ == "__main__":
    main()
