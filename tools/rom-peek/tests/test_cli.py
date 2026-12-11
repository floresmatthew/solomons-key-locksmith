from pathlib import Path

import pytest

from skpeek.cli import find_default_labels, main
from skpeek.labels import LabelFile

REPO = Path(__file__).resolve().parents[3]  # tools/rom-peek/tests -> repo root


def run(capsys, *args):
    main(list(args))
    return capsys.readouterr().out


def test_info(capsys, rom_file, label_file):
    out = run(capsys, "--rom", str(rom_file), "--labels", str(label_file), "info")
    assert "mapper 3" in out and "RESET  vector -> $8000" in out


def test_addr_needs_no_rom(capsys):
    assert "file 0x5CFC" in run(capsys, "addr", "$DCEC")


def test_read_and_find(capsys, rom_file, label_file):
    common = ["--rom", str(rom_file), "--labels", str(label_file)]
    assert "17 80 A9 80" in run(capsys, *common, "read", "$8030", "--length", "8")
    assert "TestPtrTable" in run(capsys, *common, "find", "17 80")
    out = run(capsys, *common, "find", "20 17 80")
    assert "no matches" in out and "find-refs" in out


def test_find_refs_and_trace(capsys, rom_file, label_file):
    common = ["--rom", str(rom_file), "--labels", str(label_file)]
    out = run(capsys, *common, "find-refs", "$8017")
    assert "branch" in out and "confirmed" in out
    out = run(capsys, *common, "find-refs", "$9000")
    assert "A null result is not proof" in out
    out = run(capsys, *common, "trace")
    assert "unresolved control flow" in out and "JMP ($0300)" in out


def test_add_label_writes_the_file(capsys, label_file):
    out = run(capsys, "--labels", str(label_file), "add-label", "$8010-$8017", "TestRoutineData")
    assert "added P:0010-0017:TestRoutineData" in out
    assert LabelFile.load(label_file).data_range_at(0x12).name == "TestRoutineData"
    with pytest.raises(SystemExit):
        run(capsys, "--labels", str(label_file), "add-label", "$8010", "TestRoutineData")


def test_starter_label_file_is_clean(capsys):
    path = REPO / "docs" / "rom" / "solomons_key_us.mlb"
    with pytest.raises(SystemExit) as done:
        run(capsys, "--labels", str(path), "check-labels")
    assert done.value.code == 0


def test_label_file_is_found_from_anywhere_in_the_repo():
    expected = REPO / "docs" / "rom" / "solomons_key_us.mlb"
    assert find_default_labels(REPO) == expected
    assert find_default_labels(REPO / "tools" / "rom-peek" / "src") == expected
