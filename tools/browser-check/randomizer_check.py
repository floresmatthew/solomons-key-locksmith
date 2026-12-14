"""End-to-end check of the randomizer page in a real browser (not part of pytest).

It serves the site, loads the page in Chromium with Playwright, picks the
made-up test ROM, and generates a seed: the server builds the patch, the page
applies it, fills in the finished checksum and reports it. The check then
confirms the downloaded ROM and patch with the Python code, and that the
server's stored patch matches the download. The real game is never used: for
this check only, the server's list of known ROMs also accepts the made-up ROM.

Needs Playwright with Chromium (`pip install playwright`):

    python tools/browser-check/randomizer_check.py

Screenshots and downloads go to a temporary folder, printed at the end.
"""

import sys
import tempfile
import threading
import urllib.request
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "src"), str(REPO / "tests")]

from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from site_helpers import build_test_rom, known_test_roms  # noqa: E402
from skrand.bootstrap import build_app  # noqa: E402
from skrand.core.bps import apply_patch, literal_bytes  # noqa: E402
from skrand.core.randomizer import plan_short_race  # noqa: E402
from skrand.core.rom import KNOWN_ROMS, reorder_levels  # noqa: E402
from skrand.core.seeds import parse_seed_code  # noqa: E402

OUT = Path(tempfile.mkdtemp(prefix="locksmith-check-"))
PORT = 8766
failures = []


def check(label, ok):
    print(("ok    " if ok else "FAIL  ") + label)
    if not ok:
        failures.append(label)


KNOWN_ROMS.update(known_test_roms())  # test only: accept the made-up ROM
app = build_app()
server = make_server("127.0.0.1", PORT, app, threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()

rom = build_test_rom()
(OUT / "test.nes").write_bytes(rom)
modified = bytearray(rom)
modified[100] ^= 0xFF
(OUT / "modified.nes").write_bytes(bytes(modified))

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    context = browser.new_context(accept_downloads=True, viewport={"width": 1280, "height": 900})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"http://127.0.0.1:{PORT}/randomize")

    page.set_input_files("#rom-file", str(OUT / "modified.nes"))
    page.wait_for_selector("#rom-status.status--error")
    check("a modified ROM is refused: " + page.inner_text("#rom-status"), page.is_disabled("#generate"))

    page.set_input_files("#rom-file", str(OUT / "test.nes"))
    page.wait_for_selector("#rom-status.status--ok")
    check("the test ROM is accepted: " + page.inner_text("#rom-status"), not page.is_disabled("#generate"))

    with page.expect_download() as rom_download:
        page.click("#generate")
    rom_path = OUT / rom_download.value.suggested_filename
    rom_download.value.save_as(rom_path)
    page.wait_for_selector("#result:not([hidden])")
    seed = page.inner_text("#result-seed")
    with page.expect_download() as patch_download:
        page.click("#download-patch")
    patch_path = OUT / patch_download.value.suggested_filename
    patch_download.value.save_as(patch_path)
    page.click("details summary")
    page.screenshot(path=str(OUT / "randomizer.png"), full_page=True)

    patched, patch = rom_path.read_bytes(), patch_path.read_bytes()
    expected = reorder_levels(rom, plan_short_race(parse_seed_code(seed)[1]))
    check(f"seed {seed}: the downloaded ROM is the planned Short race", patched == expected)
    check("the downloaded patch applies with every checksum verified", apply_patch(rom, patch) == patched)
    check("the patch carries no game bytes", literal_bytes(patch) == 0)

    page.wait_for_timeout(500)  # let the checksum report land
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/seeds/{seed}/patch.bps") as response:
        stored = response.read()
    check("the server's stored patch is now complete and matches", stored == patch)
    check("its finished checksum is the ROM's", int.from_bytes(stored[-8:-4], "little") == zlib.crc32(patched))

    page.click('label.pill:has-text("Original game")')
    with page.expect_download():
        page.click("#generate")
    check("typing the same seed again reuses it: " + page.inner_text("#status"),
          "already existed" in page.inner_text("#status"))

    page.fill("#seed", "0.0.1-00000001")
    page.click("#generate")
    page.wait_for_selector("#status.status--error")
    check("an old-version seed is refused: " + page.inner_text("#status"), "0.0.1" in page.inner_text("#status"))

    # The loaded ROM stays in this browser across refreshes and new visits.
    page.reload()
    page.wait_for_selector("#rom-status.status--ok")
    check("after a refresh the kept ROM is checked again and ready", not page.is_disabled("#generate"))
    other = context.new_page()
    other.on("pageerror", lambda error: errors.append(str(error)))
    other.goto(f"http://127.0.0.1:{PORT}/")
    other.wait_for_selector('[data-rom-pill][data-state="ready"]')
    check("another page shows the kept ROM in the header: " + other.inner_text("[data-rom-pill]"), True)
    other.click("[data-rom-pill]")
    other.click("[data-rom-dialog] [data-rom-forget]")
    other.wait_for_selector('[data-rom-pill][data-state="empty"]')
    other.close()
    page.reload()
    page.wait_for_timeout(500)  # give a kept ROM time to load, if one were left
    check("after Forget ROM nothing is kept", page.is_disabled("#generate")
          and page.get_attribute("[data-rom-pill]", "data-state") == "empty")

    check("no script errors", not errors)
    browser.close()
server.shutdown()

print("Output in", OUT)
sys.exit(1 if failures else 0)
