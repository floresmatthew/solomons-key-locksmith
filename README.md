# Locksmith

Locksmith is a level tool for the NES game Solomon's Key. This repo holds:

- **The website** (`src/skrand/`): it will randomize levels into challenging but
  beatable layouts, with an online level editor. The user's ROM is patched in
  their own browser and is never uploaded. Right now it is a skeleton: a small
  site, a stub data layer, and tests that enforce the layer rules.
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

## Run

With Docker:

```
docker compose up --build        # http://localhost:8000
docker build --target test -t skrand-test . && docker run --rm skrand-test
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

- The Docker files were written but not built in the environment this skeleton
  was made in, so run `docker compose up --build` once to confirm.
- ROM reading, level generation, the solver and in-browser BPS patching
  (see the spec).
- Protection for the `POST /seeds` form (CSRF) and any login, to be added with
  real features.
