# Locksmith

Locksmith is a level tool for the NES game Solomon's Key. This repo holds:

- **The website** (`src/skrand/`): it will randomize levels into challenging but
  beatable layouts, with an online level editor. The user's ROM is patched in
  their own browser and is never uploaded. Every page on the spec's site map
  exists; the ROM panel (checksum check, remember and forget) and the editor's
  block drawing work, and pages whose features are not built yet show what is
  coming.
- **ROM research tools** ([`tools/rom-peek`](tools/rom-peek)): the `sk-rom-peek`
  command for reading, disassembling and tracing the ROM, with a Claude skill.
- **The ROM knowledge base** ([`docs/rom`](docs/rom)): what is known about how the
  game stores levels and secrets, and a Mesen label file.
- **The original C# editor** ([`archive/csharp-locksmith`](archive/csharp-locksmith)),
  kept for reference and not maintained.

The goals, user stories and design are in [`docs/spec.md`](docs/spec.md).

## Layers

```
src/skrand/
  core/       pure logic, no I/O, no storage
  data/       storage (stub, in memory); services and the composition root only
  services/   business logic; the only layer that talks to data
  web/        the UI (Flask); talks to services, never to data
  bootstrap.py  composition root: wires data into services, services into web
  wsgi.py       gunicorn entry point
```

| Layer | May import |
| --- | --- |
| core | nothing from skrand |
| data | core |
| services | core, data |
| web | core, services |
| bootstrap | all layers |
| wsgi | bootstrap |

The web app is built from a `Services` object and is never given a repository.
Services return their own types (`SeedSummary`), never data-layer types.

## Pages

| Address | Page | Works now |
| --- | --- | --- |
| `/` | Home ("three doors" layout) | ROM panel |
| `/randomize` | Randomizer | Presets and seeds; the server builds a BPS patch, the browser applies it and downloads the ROM and patch |
| `/seed/<code>` | Seed page | Seed details, the old-generator warning, a link that opens the seed in the randomizer |
| `/editor` | Level editor | Blocks, start, key and door, undo and redo, problem checks, draft JSON save and load |
| `/levels` | Level browser | Empty state until stories 9 and 10 |
| `/levels/<id>`, `/editor/<id>`, `/users/<name>` | Level page, level in the editor, profile | 404 until there are levels and accounts |
| `/login`, `/logout` | Discord sign-in | Explains that sign-in is not open yet |
| `/admin/review`, `/admin/reports`, `/admin/settings` | Admin pages | 403 for everyone until there are admins |
| `/about`, `/terms`, `/privacy` | Help, draft terms, privacy | Yes |
| `/seeds/<code>`, `/health` | JSON | Yes |
| `/api/generate`, `/api/seeds/<code>/target-crc`, `/seeds/<code>/patch.bps` | Randomizer API | Yes |

The ROM panel (`web/static/js/rom.js`, in the header's ROM dialog and on the
home page) reads the file in the browser, computes CRC32 and SHA-1 with and
without the header, matches them against `KNOWN_ROMS` in `core/rom.py`, and
keeps the ROM in IndexedDB until the player forgets it, so it survives
refreshes and new visits. The randomizer page's own
drop zone hands its file to the same panel, so the header and the randomizer
always agree, and a remembered ROM is ready on the randomizer at once. SHA-1
needs a secure page (https, or localhost). No template has a form that can send
a file; `tests/test_web.py` checks that. Every page styles with the tokens in
`web/static/css/locksmith.css`.

## Run

With Docker:

```
docker compose up --build -d     # http://localhost:8000, container "locksmith-web"
docker compose run --rm test     # both test suites in a container
docker compose down
```

Without Docker:

```
python -m venv .venv && . .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"                           # the website and sk-rom-peek
python -m pytest                                  # both test suites
gunicorn --workers 1 --threads 4 skrand.wsgi:app
```

## Tests that guard the layers

`tests/test_architecture.py` has three groups:

1. The real source tree obeys the table above. It is checked statically with
   `ast`, so nothing is imported. Relative imports, `from skrand import data`,
   imports inside functions or `TYPE_CHECKING` blocks, and dynamic imports
   (`importlib`, `__import__`) are all caught.
2. The checker is tested against code that breaks the rules, so a passing run
   means something.
3. At runtime the web app holds only services, and services return no
   data-layer objects.

A new top-level package must be added to `ALLOWED_IMPORTS` in
`tests/import_rules.py`, so every addition gets a layer decision.

Python cannot make attributes truly private, so these tests guard the usual
routes (imports, wiring, return types). Deliberately bypassing them is still
possible, so code review matters.

## Data layer

`SeedRepository` (`data/repository.py`) is the contract. `InMemorySeedRepository`
loses everything on restart and is per process, which is why the container runs
one gunicorn worker with threads. To add a real database, implement
`SeedRepository`, add it to `IMPLEMENTATIONS` in
`tests/test_seed_repository_contract.py`, and pass it to `build_app` in
`bootstrap.py`.

## Not built yet

- The editor's JavaScript has only been run by hand, not by an automated
  browser check.
- Level generation beyond reordering, and the solver (see the spec).
- CSRF protection for the JSON API and any login, to be added with real
  features.
