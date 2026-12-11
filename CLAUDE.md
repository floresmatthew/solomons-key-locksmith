# CLAUDE.md

Locksmith: a level editor and randomizer website for the NES game Solomon's Key.

- **Spec:** `docs/spec.md` holds the goals, user stories (with status) and design.
  It is the source of truth; update it when a story's boxes are done or a decision
  changes.
- **ROM facts** live in the research repo, github.com/floresmatthew/solomons-key-rom-peek
  (`docs/rom_reference.md`), with the `sk-rom-peek` tool and its skill. Research the
  ROM there, not here.
- **Layers:** `src/skrand/` has `core` (pure logic), `data` (storage), `services`
  (business logic) and `web` (Flask UI). The UI never imports `data`;
  `tests/test_architecture.py` enforces the rules in `tests/import_rules.py`.
- **The ROM is never committed, uploaded or logged.** ROM patching runs in the
  user's browser. `.gitignore` blocks `*.nes`, `*.bps` and `*.ips`.
- **Tests:** `python -m pytest` must pass after every change. Tests use made-up
  data, never the real ROM.
- `archive/csharp-locksmith/` is the original C# editor, kept for reference only.
