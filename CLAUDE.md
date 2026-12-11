# CLAUDE.md

Research tooling for the Solomon's Key (NES) ROM, supporting the Locksmith level
editor and randomizer (github.com/floresmatthew/solomons-key-locksmith).

- **Inspecting the ROM:** load the `solomons-key-rom-peek` skill
  (`.claude/skills/solomons-key-rom-peek/SKILL.md`) and use `sk-rom-peek`, not
  one-off Python. Start from `docs/rom_map.md`.
- **Knowledge base:** `labels/solomons_key_us.mlb` (Mesen label file) and
  `labels/research.json`. Record what you confirm, with its source.
- **The ROM is never committed** or pasted into files. `.gitignore` blocks
  `*.nes`. Point the tool at it with `--rom` or `SK_ROM`.
- **Tests:** `python -m pytest` must pass after every change. Tests use the
  hand-built ROM in `tests/romkit.py`, never the real game.
- **Layout:** tool logic in `src/skpeek/` (one module per concern), the CLI in
  `src/skpeek/cli.py`, tests in `tests/`.
- When something you learn contradicts this file, the skill or
  `docs/rom_map.md`, update it in the same change.
