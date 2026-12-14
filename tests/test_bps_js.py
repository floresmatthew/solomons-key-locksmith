"""The browser's BPS applier (static/js/bps.js) against patches the Python code
makes. Runs the JavaScript with Node; skipped where Node is not installed."""

import json
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

import pytest

from site_helpers import build_test_rom, known_test_roms
from skrand.core.bps import create_patch, encode_number, finalize_patch, apply_patch
from skrand.core.randomizer import build_patch

NODE = shutil.which("node")
BPS_JS = Path(__file__).resolve().parents[1] / "src/skrand/web/static/js/bps.js"

pytestmark = pytest.mark.skipif(NODE is None, reason="Node is not installed")

RUNNER = """
global.window = {};
require(process.argv[2]);
const fs = require("fs");
const [source, patch] = [process.argv[3], process.argv[4]].map(f => new Uint8Array(fs.readFileSync(f)));
const verify = process.argv[5] === "1";
try {
  const out = window.LocksmithBps.apply(source, patch, verify);
  const finished = window.LocksmithBps.finalize(patch, window.LocksmithBps.crc32(out));
  fs.writeFileSync(process.argv[6], out);
  fs.writeFileSync(process.argv[7], finished);
  console.log(JSON.stringify({ ok: true, crc: window.LocksmithBps.hex(window.LocksmithBps.crc32(out)) }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, error: e.message }));
}
"""


def run_js(tmp_path, source: bytes, patch: bytes, verify: bool):
    files = {name: tmp_path / name for name in ("runner.js", "source", "patch", "out", "finished")}
    files["runner.js"].write_text(RUNNER)
    files["source"].write_bytes(source)
    files["patch"].write_bytes(patch)
    result = subprocess.run(
        [NODE, str(files["runner.js"]), str(BPS_JS), str(files["source"]), str(files["patch"]),
         "1" if verify else "0", str(files["out"]), str(files["finished"])],
        capture_output=True, text=True, check=True,
    )
    status = json.loads(result.stdout)
    if status["ok"]:
        status["out"] = files["out"].read_bytes()
        status["finished"] = files["finished"].read_bytes()
    return status


def test_js_applies_a_server_patch_and_finishes_it(tmp_path):
    rom = build_test_rom()
    built = build_patch("0.1.0-00000005", "short-race", next(iter(known_test_roms())), known_test_roms())
    result = run_js(tmp_path, rom, built.patch, verify=False)
    assert result["ok"], result
    expected = apply_patch(rom, built.patch, verify_target=False)
    assert result["out"] == expected
    assert result["crc"] == f"{zlib.crc32(expected):08X}"
    assert result["finished"] == finalize_patch(built.patch, zlib.crc32(expected))


def test_js_applies_literal_and_target_copy_patches(tmp_path):
    source = bytes(4096)
    target = bytearray(source)
    target[10:14] = b"\xab\xcd\xef\x01"
    result = run_js(tmp_path, source, create_patch(source, bytes(target)), verify=True)
    assert result["ok"] and result["out"] == bytes(target)

    body = b"BPS1" + encode_number(6) + encode_number(6) + encode_number(0)
    body += encode_number(((2 - 1) << 2) | 1) + b"AB"
    body += encode_number(((4 - 1) << 2) | 3) + encode_number(0)
    body += struct.pack("<II", zlib.crc32(b"\0" * 6), zlib.crc32(b"ABABAB"))
    body += struct.pack("<I", zlib.crc32(body))
    result = run_js(tmp_path, b"\0" * 6, body, verify=True)
    assert result["ok"] and result["out"] == b"ABABAB"


def test_js_refuses_the_wrong_rom(tmp_path):
    rom = build_test_rom()
    built = build_patch("0.1.0-00000005", "short-race", next(iter(known_test_roms())), known_test_roms())
    result = run_js(tmp_path, rom[:-1] + b"\x00", built.patch, verify=False)
    assert not result["ok"] and "different ROM" in result["error"]
