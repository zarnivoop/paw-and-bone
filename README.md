# Paw & Bone — Cursed Relics

*A Cursed Relics job.*

**[▶ Play Paw & Bone in your browser](https://zarnivoop.github.io/paw-and-bone/)** · [Download the v0.19.0 static bundle](https://github.com/zarnivoop/paw-and-bone/releases/tag/v0.19.0)

Paw & Bone is a **1–4 player local co-op, top-down pixel-art twin-stick action roguelike slice**. A scrappy cat-and-dog relic-hunting guild takes cursed contracts for a very shady tanuki shopkeeper, The Fence. Pick a scenario pin, choose your guild hero, clear each map's skirmish room and guardian room, and decide whether to risk the optional side room and the camp detour before the next fight.

The game is built on **Blood 0.0.23** (authoritative rules/state in WebAssembly) with a custom Canvas 2D + HTML/CSS browser shell. It runs in a desktop browser, on a TV browser with the Gamepad API, or on an NVIDIA Shield with Bluetooth controllers.

![Start page](blood-spike/docs/screenshots/start.png)

## What's in the slice (v0.19.0)

- **8 guild heroes** (4 cats, 4 dogs), each with a base weapon and one of **8 active abilities**; 1–4 local players with unique picks and swaps.
- **4 maps**, each with two main combat rooms — **skirmish → guardian** — plus an optional **side/treasure room** off the skirmish room and an optional **camp detour** that can be entered from the side room and exited into the guardian room. The vault is a **sequential Owlbear → Griffin finale**.
- **5 multi-phase bosses** (11 phases) with telegraphed lanes, cones, rings and phase shifts; guardian rooms stay boss-only.
- **13 enemy kinds**, **21 weapons**, **8 abilities**, **8 curses** and **16 blessings**; cursed pickups are deliberate (Space/Y), and the Fence's camp has reusable altars and one-copy weapon displays.
- **7 scenario pins**, **13 badges**, a persistent local guild profile and **Unlocks** ledger.
- **Controller/TV support**: standard gamepad mapping, 8BitDo A/B-swap tolerance, controller-only menus/pause/end flow, Controller test overlay, fullscreen and audio-unlock handling.

| Skirmish rooms — two exits | Side room — three guards + treasure | Camp → guardian detour |
|---|---|---|
| ![Skirmish room](blood-spike/docs/screenshots/skirmish-forest.png) | ![Side room](blood-spike/docs/screenshots/side-forest.png) | ![Camp detour](blood-spike/docs/screenshots/camp-detour.png) |

| Vault room 2/2 — Griffin | Winning report — three-state cards | Side rooms contact sheet |
|---|---|---|
| ![Griffin](blood-spike/docs/screenshots/boss-griffin.png) | ![Report](blood-spike/docs/screenshots/end-killers.png) | ![Side rooms](blood-spike/web/assets/rooms/previews/side-contact.png) |

More screenshots are in [`blood-spike/docs/screenshots`](blood-spike/docs/screenshots), and the full feature/test history is in [`blood-spike/README.md`](blood-spike/README.md).

## Controls

| Action | Keyboard + mouse | Gamepad |
|---|---|---|
| Move / aim | WASD / mouse | LS / RS |
| Fire / ability | LMB or J / Q or RMB | RT or A / X or RB |
| Action (pickup, buy, redeem) | Space (E/F in camp) | Y (B in camp) |
| Stock guide / pause | H / Esc or P | Back/Select / Start |
| Unlocks | L | Y (start page or Missions) |
| Menus | Arrows / Enter / Esc | D-pad / A / B (or Select/Back) |
| Fullscreen | F or footer button | Start-page Fullscreen button |

## Play on a TV or NVIDIA Shield

Run `sh scripts/serve.sh 8765` from `blood-spike/` and open the printed `http://<PC-IP>:8765/` URL on the Shield. Use a browser that exposes the **Gamepad API** — a sideloaded Chromium-based browser is the most reliable choice; TV Bro 2.1.4+ in Direct navigation mode also works. See [`blood-spike/README.md`](blood-spike/README.md#play-on-nvidia-shield--tv) for pairing, controller-only flow and the Steam Link/Moonlight fallback.

## Run locally

No build step is needed to play; the compiled WASM is checked in.

```sh
cd blood-spike
sh scripts/serve.sh 8765
# open http://127.0.0.1:8765/
```

Useful URLs: `?demo=1` (seeded four-bot demo), `?demo=1&contract=vault` (vault route), `?demo=1&seed=58` (revived/fallen/never-down QA run), `?demo=1&noauto=1` (stop at camp for manual input). Local-only server: `sh scripts/serve.sh 8765 127.0.0.1`.

You can also serve the packaged runtime directly:

```sh
python3 -m http.server 8765 --directory blood-spike/web
```

## Build and test

Node tests run against the checked-in WASM without the Blood toolchain:

```sh
cd blood-spike
node --test tests/engine.test.mjs tests/input.test.mjs tests/render.test.mjs tests/feedback.test.mjs \
  tests/contracts.test.mjs tests/profile.test.mjs tests/vitals.test.mjs tests/killers.test.mjs tests/bosses.test.mjs
# 128/128 tests
```

The full build (Blood checks, WASM compile, Node tests) needs **Blood 0.0.23** at `blood-spike/.tools/blood/bin/blood`; install with:

```sh
cd blood-spike
sh tools/install-blood.sh --version 0.0.23 --root .tools/blood
sh scripts/build.sh
```

Browser probes and the full Playwright smoke live in `blood-spike/qa/` and `blood-spike/tests/browser-smoke.cjs`. They expect Playwright + Chromium; point them at your install with `PLAYWRIGHT_MODULE` and `CHROME_PATH` (defaults assume `playwright-core` and Playwright's browser). The full browser smoke has not been re-run since v0.11.5; targeted Chromium probes for v0.19.0 passed. See [`blood-spike/README.md`](blood-spike/README.md#verified) for all evidence and honest limits.

## Repository layout

```text
blood-spike/
  engine/       Blood rules/state + WASM ABI (spike.blood, tests)
  web/          playable build: index.html, CSS, ES modules, WASM, assets,
                room JSON/generators/notes, art/audio licences
  tests/        Node integration tests + Playwright browser smoke
  scripts/      build, no-cache dev server, static packaging, asset/audio tools
  qa/           targeted Chromium probes, bot simulations, screenshot captures
  docs/         screenshots
  README.md     full development log, design notes and verification history
.github/workflows/pages.yml   CI tests + auto-deploy to GitHub Pages
```

## GitHub Pages deployment

GitHub Pages is served directly from the `main` branch (`/`), so every push to `main` **auto-deploys** the site. The root `index.html` forwards to the game at [`blood-spike/web/`](blood-spike/web/index.html), which runs entirely client-side with relative paths and checked-in WASM; no build step is required at deploy time. The clean standalone runtime zip is attached to the [v0.19.0 release](https://github.com/zarnivoop/paw-and-bone/releases/tag/v0.19.0) and can be built locally with `python3 scripts/package_web.py` from `blood-spike/`.

Playable URL: **[zarnivoop.github.io/paw-and-bone](https://zarnivoop.github.io/paw-and-bone/)**.

## Licences and credits

- **Original code, documentation, original art and synthesized audio** in this repository are released under the **MIT License** — see [`LICENSE`](LICENSE).
- **Third-party art and audio** retain their own licences; the shipped files are documented in [`blood-spike/web/assets/LICENSES`](blood-spike/web/assets/LICENSES). They include Ninja Adventure (CC0), 8-bit Adventure Pack (CC0), 0x72 DungeonTileset II (CC0), Pixel Crawler Free Exterior (free commercial), Pixelwright Fantasy Creatures v2.0 (free commercial), and Tiny Tileset Boss Pack LITE (free commercial). Full source credits are in [`blood-spike/web/assets/LICENSES`](blood-spike/web/assets/LICENSES) and [`blood-spike/README.md`](blood-spike/README.md#assets-and-credits).
- **Not redistributed here:** the raw art-research archive, downloaded third-party source packs and old audio masters. They were used to produce the shipped assets and remain outside this repository.
- **Blood** — Anomaly, MIT; compiler 0.0.23 is installed locally for development and is not committed.

## Known limits

This is a playable vertical slice, not a live-service roguelike: it is local co-op only (no online play, accounts or cloud save), has no mid-run save/resume, and runs as a fixed scenario → map → room sequence (two main rooms plus one optional side room per map; no route-level branching yet). The side room, camp detour and later balance passes are first-pass tuning without human playtests. The full browser smoke has not been re-run since v0.11.5 (the source is updated through v0.19.0; targeted probes are current), and no physical Shield/8BitDo hardware was available on the build host. Audio is fixed at the authored volume (no in-game mute slider). See [`blood-spike/README.md`](blood-spike/README.md#known-gaps-and-honest-limits) for the complete list.
