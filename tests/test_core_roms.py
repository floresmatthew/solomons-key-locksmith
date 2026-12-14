from skrand.core.roms import KNOWN_ROMS, find_rom, known_roms_for_browser


def test_us_rom_is_found_with_or_without_its_header():
    assert find_rom("B7A00D99").region == "US"
    assert find_rom("40684e95").region == "US"


def test_unknown_checksum_is_none():
    assert find_rom("00000000") is None


def test_browser_table_matches_the_known_roms():
    table = known_roms_for_browser()
    assert len(table) == len(KNOWN_ROMS)
    assert {"name", "region", "supported", "crc32", "crc32_no_header"} <= set(table[0])
