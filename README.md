# Paw & Bone — Cursed Relics

*A Cursed Relics job.*

**[▶ Play in your browser](https://zarnivoop.github.io/paw-and-bone/)** · **[Download v0.19.0 zip](https://github.com/zarnivoop/paw-and-bone/releases/tag/v0.19.0)** · [Full dev log & evidence](blood-spike/README.md)

Paw & Bone is a **1–4 player local co-op, top-down pixel-art twin-stick roguelike slice**. A scrappy cat-and-dog relic-hunting guild takes cursed contracts for The Fence, a very shady tanuki shopkeeper. Rules and state run in **Blood 0.0.23 / WebAssembly**; rendering, UI and audio are a custom Canvas 2D + HTML/CSS shell. It plays in desktop browsers, TV browsers with the Gamepad API, and on NVIDIA Shield with Bluetooth controllers.

![Four-bot demo — forest skirmish, King Slime, The Fence's camp, vault Owlbear, Griffin and the contract report](blood-spike/docs/demo.gif)

*Highlights from the seeded four-bot demo (`?demo=1`): forest skirmish → King Slime → The Fence's camp → vault Owlbear → Griffin → contract report. [Play the full auto-demo in your browser →](https://zarnivoop.github.io/paw-and-bone/?demo=1)*

| Start page | Skirmish → optional side room | Camp detour into the guardian room |
|---|---|---|
| ![Start page](blood-spike/docs/screenshots/start.png) | ![Side room](blood-spike/docs/screenshots/side-forest.png) | ![Camp detour](blood-spike/docs/screenshots/camp-detour.png) |

## What's in the slice (v0.19.0)

- **8 guild heroes** (4 cats, 4 dogs), **8 abilities**, **21 weapons**, **8 curses**, **16 blessings**, **13 enemy kinds** and **5 multi-phase bosses** (11 phases).
- **4 maps**, each with **skirmish → guardian** rooms plus an optional **side/treasure room** (three heavier guards, two crates, a guaranteed weapon) and a **camp detour** you can enter from the side room and exit into the guardian room. The vault is a **sequential Owlbear → Griffin finale**.
- **7 scenario pins**, **13 badges**, persistent local guild profile and Unlocks ledger; controller-only menus/pause/end, 8BitDo A/B tolerance, Controller test, fullscreen and audio-unlock handling.
- **128 Node tests**, 20/20 direct and 20/20 side-branch bot runs, targeted Chromium probes for v0.19.0. The full browser smoke has not been re-run since v0.11.5 (source updated through v0.19.0).

## Controls

`WASD` move · mouse aim · LMB fire · Q / RMB ability · Space / Y action (pickup, buy, redeem) · H stock guide · Esc pause · L Unlocks · F fullscreen.  
Pad: LS move · RS aim · RT fire · X / RB ability · Y action · Back stock guide · Start pause. The complete table and TV setup are in [`blood-spike/README.md`](blood-spike/README.md#play-on-nvidia-shield--tv).

## Run it

No build step is needed to play; the compiled WASM is checked in.

```sh
cd blood-spike
sh scripts/serve.sh 8765     # http://127.0.0.1:8765/
```

Try `?demo=1` (seeded four-bot demo), `?demo=1&contract=vault`, `?demo=1&seed=58` (three-state QA run) or `?demo=1&noauto=1` (manual camp input). To test the checked-in WASM without the Blood toolchain:

```sh
cd blood-spike
node --test tests/engine.test.mjs tests/input.test.mjs tests/render.test.mjs tests/feedback.test.mjs \
  tests/contracts.test.mjs tests/profile.test.mjs tests/vitals.test.mjs tests/killers.test.mjs tests/bosses.test.mjs
```

A full rebuild (`sh scripts/build.sh`) needs **Blood 0.0.23** in `blood-spike/.tools/blood` (install with `sh tools/install-blood.sh --version 0.0.23 --root .tools/blood`). Browser probes and smoke tests use Playwright; point them at your install with `PLAYWRIGHT_MODULE` and `CHROME_PATH`.

**Auto-deploy:** GitHub Pages serves `main` directly, so every push rebuilds the site. Root [`index.html`](index.html) forwards to the playable build at [`blood-spike/web/`](blood-spike/web/index.html); the v0.19.0 release zip is attached to [the release](https://github.com/zarnivoop/paw-and-bone/releases/tag/v0.19.0) and built with `python3 scripts/package_web.py`.

## Repo & licences

`blood-spike/` holds the engine, web build, tests, QA probes, build scripts, screenshots and the full development log. Original code, docs and original art/audio are **MIT** ([LICENSE](LICENSE)); bundled third-party art/audio keep their own licences in [`blood-spike/web/assets/LICENSES`](blood-spike/web/assets/LICENSES). Raw art-research downloads, third-party source packs and old audio masters are not redistributed here.

**Known limits:** local co-op only (no online play/accounts), no mid-run save/resume, fixed scenario → map → room sequence with one optional side room (no route-level branching), first-pass side/camp balance, no human playtests and no physical Shield/8BitDo on the build host; audio is fixed at the authored volume. Full list: [`blood-spike/README.md`](blood-spike/README.md#known-gaps-and-honest-limits).
