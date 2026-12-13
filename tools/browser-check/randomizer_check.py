"""End-to-end check of the randomizer page in a real browser (not part of pytest).

It serves the site, loads the page in Chromium with Playwright, runs the Python
core in Pyodide, generates a seed from the made-up test ROM, and checks that the
downloaded ROM and BPS patch match what the same code produces in plain Python.
The real game is never used: the browser's copy of the core is told to accept
the made-up ROM's checksum, for this check only.

Needs Playwright with Chromium, and a local copy of Pyodide (no CDN access):

    npm pack pyodide@0.27.7 && tar xzf pyodide-0.27.7.tgz
    SK_PYODIDE_DIR=$PWD/package python tools/browser-check/randomizer_check.py

Screenshots and downloads go to a temporary folder, printed at the end.
"""
import io, os, sys, tempfile, threading, zipfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "src"), str(REPO / "tests")]
from flask import send_from_directory
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright

from site_helpers import build_test_rom, known_test_roms
from skrand.bootstrap import build_app
from skrand.core.bps import apply_patch
from skrand.core.randomizer import generate
from skrand.web import routes

PYO = Path(os.environ["SK_PYODIDE_DIR"])
OUT = Path(tempfile.mkdtemp(prefix="locksmith-check-"))
crc, known = next(iter(known_test_roms().items()))

# Test-only: the browser's copy of the core also accepts the made-up ROM.
real = routes._core_archive()
buf = io.BytesIO()
with zipfile.ZipFile(io.BytesIO(real)) as src, zipfile.ZipFile(buf, "w") as dst:
    for name in src.namelist():
        data = src.read(name)
        if name == "skrand/core/rom.py":
            data += f'\nKNOWN_ROMS["{crc}"] = KnownRom("Test ROM", "US")\n'.encode()
        dst.writestr(name, data)
routes._core_archive = lambda: buf.getvalue()

app = build_app()
app.config["SK_PYODIDE_URL"] = "/pyodide/"
app.add_url_rule("/pyodide/<path:name>", "pyodide", lambda name: send_from_directory(PYO, name))
srv = make_server("127.0.0.1", 8766, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()

rom = build_test_rom()
(OUT / "test.nes").write_bytes(rom)
bad = bytearray(rom); bad[100] ^= 0xFF
(OUT / "modified.nes").write_bytes(bytes(bad))

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(accept_downloads=True, viewport={"width": 1280, "height": 900})
    page.on("console", lambda m: print("console:", m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8766/randomize")
    page.set_input_files("#rom-file", str(OUT / "modified.nes"))
    page.wait_for_selector("#rom-status.status--error", timeout=90000)
    print("modified ROM:", page.inner_text("#rom-status"))
    print("generate disabled:", page.is_disabled("#generate"))

    page.set_input_files("#rom-file", str(OUT / "test.nes"))
    page.wait_for_selector("#rom-status.status--ok", timeout=60000)
    print("test ROM:", page.inner_text("#rom-status"))
    with page.expect_download(timeout=60000) as dl:
        page.click("#generate")
    download = dl.value
    path = OUT / download.suggested_filename
    download.save_as(path)
    page.wait_for_selector("#result:not([hidden])")
    seed = page.inner_text("#result-seed")
    print("status:", page.inner_text("#status"), "| seed:", seed, "| file:", download.suggested_filename)
    with page.expect_download() as dl2:
        page.click("#download-patch")
    patch_path = OUT / dl2.value.suggested_filename
    dl2.value.save_as(patch_path)
    page.click("details summary")
    page.screenshot(path=str(OUT / "randomizer-dark.png"), full_page=True)

    expected = generate(rom, seed, "short-race", known_test_roms())
    print("browser ROM matches server Python:", path.read_bytes() == expected.rom)
    print("browser patch applies:", apply_patch(rom, patch_path.read_bytes()) == expected.rom)

    page.fill("#seed", "0.0.1-00000001")
    page.click("#generate")
    page.wait_for_selector("#status.status--error")
    print("old seed:", page.inner_text("#status"))

    page.click(".theme-toggle")
    page.fill("#seed", "")
    page.screenshot(path=str(OUT / "randomizer-light.png"), full_page=True)
    browser.close()
srv.shutdown()
print('Output in', OUT)
