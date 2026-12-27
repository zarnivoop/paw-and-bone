#!/usr/bin/env python3
"""Build a self-contained static zip of Paw & Bone for any web host / itch.io.

Usage: python3 scripts/package_web.py

The zip has index.html at its root and includes only runtime files (no build
scripts, docs, generators or preview sheets). Upload/extract it on any static
host, or open it via a browser. For NVIDIA Shield, a TV browser can load the
hosted URL directly; alternatively serve the project over LAN with
`sh scripts/serve.sh 8765`.
"""
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DIST = ROOT / "dist"
EXCLUDE_DIRS = {"_build", "previews"}
EXCLUDE_SUFFIXES = {".py", ".md"}
EXCLUDE_NAMES = {"weapons-preview.png", "heroes-preview.png"}


def include(path: Path) -> bool:
    rel = path.relative_to(WEB)
    if any(part in EXCLUDE_DIRS for part in rel.parts):
        return False
    if path.suffix in EXCLUDE_SUFFIXES:
        return False
    if path.name in EXCLUDE_NAMES or path.name.endswith("-preview.png"):
        return False
    return True


def main() -> None:
    version = json.loads((ROOT / "package.json").read_text())["version"]
    out = DIST / f"paw-and-bone-v{version}.zip"
    files = sorted(p for p in WEB.rglob("*") if p.is_file() and include(p))
    DIST.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in files:
            z.write(path, path.relative_to(WEB).as_posix())
        z.writestr("PLAY_ON_SHIELD.txt", "\n".join([
            f"Paw & Bone v{version} — static browser build",
            "",
            "ON A PC / LAN (simplest, no upload):",
            "  In the project folder run:  sh scripts/serve.sh 8765",
            "  The server prints a 'Shield / LAN' URL such as http://<PC-IP>:8765/.",
            "  Open that URL on the Shield (same Wi-Fi/network).",
            "",
            "ON A STATIC HOST (no PC needed at play time):",
            "  Upload/extract this zip to itch.io (HTML5), GitHub Pages, Netlify, or any",
            "  static web server. index.html is at the zip root. Open the resulting URL.",
            "",
            "ON NVIDIA SHIELD:",
            "  Shield TVs do not ship with Chrome; install a browser that exposes the",
            "  Gamepad API to web pages. Most reliable: a sideloaded Chromium-based browser",
            "  (Chrome/Chromium for Android TV). TV Bro (2.1.4+) is remote-friendly and has a",
            "  'Direct navigation mode' for gamepad games -- open the lobby's 'Controller test'",
            "  button to confirm pads are visible before playing. TV browsers that only turn a",
            "  controller into a mouse/cursor will not work.",
            "  Pair controllers in Shield Settings -> Remotes & accessories -> Pair new",
            "  remote/accessory (Xbox pair button; PS Share+PS / Create+PS; Switch Pro sync).",
            "  Keep the PC awake and allow TCP 8765 on the PC firewall if prompted.",
            "  Open the LAN URL in the browser. The 1280x720 stage scales and centres against",
            "  the visible viewport for 1080p/4K. Use the start page's Fullscreen button, press",
            "  F, or let a TV-like browser auto-enter fullscreen on the first arrow/OK press.",
            "  If sound is silent, press OK on the Shield remote or click once -- browsers block",
            "  audio until a user gesture; the game shows a hint and then starts the title music.",
            "",
            "CONTROLLER-ONLY FLOW (standard button/axis order):",
            "  Start page: any face button (A/B/X/Y) or Start wakes the pad, joins P1 and",
            "  opens New Game; D-pad up/down moves between New Game / Unlocks / About;",
            "  Y opens Unlocks; Esc/B/Back closes an overlay. Hero select: the gold Open",
            "  Missions button is auto-focused; D-pad / LB / RB switches hero through the",
            "  eight-member guild roster (v0.15 adds Pickle, Tofu, Bramble and Pepper); the",
            "  roster strip under the seats marks who is in the party; any face",
            "  button or Start joins/continues; Back/Select returns to the main menu.",
            "  (8BitDo Android/D-input pads swap A and B in the OS -- any face button",
            "  confirms on menus, so both physical A and B continue; Back/Select is back.)",
            "  Missions: D-pad / LB / RB selects a scenario pin; A (or any face button on",
            "  8BitDo/Switch pads) takes it; B or Back/Select goes back. Y opens Unlocks",
            "  (saved guild: badges, routes, rank, recent runs); Esc/B/Back closes it.",
            "  Play: LS move · RS aim · RT or A fire · X or RB ability (works while firing)",
            "  Y action/pickup/buy/redeem · B camp altar/display alternative · Back/Select",
            "  stock guide · Start pause/inventory.",
            "  Every map has two main rooms: a skirmish room first (four non-boss foes; Owlbear",
            "  guards the vault's first room), then a boss-only guardian room. The cleared",
            "  skirmish room's left-door side room is optional: three heavier guards, two crates",
            "  and a guaranteed weapon; it can take you into The Fence's camp before the",
            "  guardian, and that camp exits into the guardian room. Clear the guardian to count",
            "  the map; after it, The Fence's camp door or the onward/finish door. The vault",
            "  finale is sequential: Owlbear's room, then Griffin's.",
            "  King Slime (glade), Kitsune (oasis), Basilisk (ruins), Owlbear and Griffin (vault)",
            "  change form and pattern at set health (2 phases each; Griffin has 3). The wide",
            "  boss panel shows the name and long health bar; watch its warning and the floor",
            "  telegraphs -- step out of lanes, cones and rings.",
            "  Pause: Start pauses/resumes; D-pad / arrows select Resume or Abandon; A/Enter",
            "  confirms; B/Esc or Back/Select resumes.",
            "  Win/wipe report: D-pad / arrows choose Run it again / Pick another contract /",
            "  Back to lobby; A/Enter confirms; B/Esc or Back/Select goes back to hero select. The report",
            "  also lists any new badges and routes unlocked by that run.",
            "  Start page 'Controller test' (click or T): shows every pad the browser exposes, its",
            "  id, mapping, pressed button numbers, axes and the game's mapped actions. If no",
            "  pad appears, this browser is not exposing the Gamepad API. On Android",
            "  Chrome/Chromium the Shield, Xbox 360/One/Series Bluetooth, DualShock 3/4,",
            "  DualSense, Switch, Stadia and unknown pads are mapped to standard order.",
            "  Pads appear after their first button press; that first press joins P1. If a",
            "  pad sleeps/disconnects the hero stops; reconnect the same pad and it resumes.",
            "  Up to four controllers can join for local co-op; each picks their own hero.",
            "  Keyboard/mouse: WASD · mouse aim · click fire · Q/right-click ability ·",
            "  Space/Y action · E/B camp alternative · H guide · L Unlocks ·",
            "  Esc/P pause/inventory. Start page: arrows/Enter choose New Game, Unlocks or",
            "  About. Progress saves per browser in localStorage; New Game continues your",
            "  saved guild; demo runs never touch it (clearing site data resets it).",
            "  Verified in Chromium with simulated pads (standard Xbox-style, raw-mapping",
            "  Android pad, WebView-style first-press wake), not on physical Shield hardware.",
            "",
            "IF THE SHIELD BROWSER HAS NO GAMEPAD SUPPORT:",
            "  Run the game in a desktop browser on a PC and stream that window to the Shield",
            "  with Steam Link (add Chromium/Chrome as a non-Steam app or stream the desktop)",
            "  or Moonlight/Sunshine. The Shield controller then acts as a PC gamepad.",
        ]))
    print(f"static bundle: {out} ({out.stat().st_size} bytes, {len(files)} game files + PLAY_ON_SHIELD.txt)")


if __name__ == "__main__":
    main()
