# CLAUDE.md

Locksmith: a level editor and randomizer website for the NES game Solomon's Key,
plus the tools used to research the game's ROM.

- **Spec:** `docs/spec.md` holds the goals, user stories (with status) and design.
  It is the source of truth; update it when a story's boxes are done or a decision
  changes. The old Claude Doc "Archived: Solomon's Key randomizer spec" is a
  frozen copy from 2026-12-13: never update it.
- **ROM knowledge base:** `docs/rom/` holds what is known about the ROM:
  `rom_reference.md` (level format, constellations, tilesets, colors, bonus rooms,
  item flags, open research questions), `rom_map.md` (where to start looking),
  `solomons_key_us.mlb` (Mesen label file) and `research.json`. Record what you
  confirm, with its source, in the label file and `rom_reference.md` in the same change.
- **Inspecting the ROM:** load the `solomons-key-rom-peek` skill
  (`.claude/skills/solomons-key-rom-peek/SKILL.md`) and use the `sk-rom-peek`
  command (`tools/rom-peek/`), not one-off Python.
- **Layout:** `src/skrand/` is the website: `core` (pure logic; seeded randomness
  comes from `core/rng.py`, never `random`), `data` (storage), `services` (business
  logic) and `web` (Flask UI). Pages extend
  `web/templates/base.html` (site header with the dark/light toggle) and style only
  with the color tokens in `web/static/css/locksmith.css`, never raw colors. The UI
  never imports `data`; `tests/test_architecture.py` enforces the rules in
  `tests/import_rules.py`.
  `tools/rom-peek/src/skpeek/` is the research tool, with its tests in
  `tools/rom-peek/tests/`. `archive/csharp-locksmith/` is the original C# editor,
  kept for reference only.
- **Setup:** `pip install -e ".[dev]"` at the repo root installs both the website
  and `sk-rom-peek`.
- **The ROM is never committed, uploaded, logged or pasted into files.** The server
  builds BPS patches without a ROM, only from addresses recorded in
  `docs/rom/rom_reference.md` (copies within the player's ROM, or bytes the project
  creates); the browser applies them. Never add code that makes the server read ROM
  bytes. `core/bps.py` and `web/static/js/bps.js` implement the same format and
  change together. `.gitignore` blocks `*.nes`, `*.bps`,
  `*.ips`, `*.bin` and `roms/`; keep a local copy in `roms/` and point the tool at
  it with `--rom` or `SK_ROM`.
- **Tests:** `python -m pytest` at the repo root runs both suites and must pass
  after every change (`tests/test_bps_js.py` needs Node, and is skipped without it).
  After changing the randomizer page or `core`, also run
  `tools/browser-check/randomizer_check.py` (needs Playwright). Tests use made-up
  data and hand-built ROMs (`tools/rom-peek/tests/romkit.py`, and
  `build_test_rom` in `tests/site_helpers.py`), never the real game. Website test helpers live
  in `tests/site_helpers.py`, not in `conftest.py`.
- **Spelling:** American English everywhere (color, behavior, gray, license, center),
  in docs, code, identifiers and label names.
- When something you learn contradicts this file, the skill or a doc under `docs/`,
  update it in the same change.
