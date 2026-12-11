import pytest

import romkit
from skpeek.labels import LabelFile
from skpeek.rom import Rom
from skpeek.trace import trace


@pytest.fixture
def rom():
    return Rom(romkit.build())


@pytest.fixture
def rom_file(tmp_path):
    path = tmp_path / "test.nes"
    path.write_bytes(romkit.build())
    return path


@pytest.fixture
def label_file(tmp_path):
    path = tmp_path / "test.mlb"
    path.write_text(romkit.LABELS, encoding="utf-8")
    return path


@pytest.fixture
def labels(label_file):
    return LabelFile.load(label_file)


@pytest.fixture
def traced(rom, labels):
    return trace(rom, labels)
