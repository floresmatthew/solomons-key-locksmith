import zlib

import pytest

from site_helpers import build_test_rom, known_test_roms
from skrand.core.bps import (
    TARGET_CRC_UNKNOWN, apply_patch, finalize_patch, literal_bytes, patch_info,
)
from skrand.core.randomizer import (
    GOLDEN_WINGS, LAST_WINGS_SLOT, PRESETS, SET_ENDERS, SLOT_EXTRAS,
    GenerationError, build_patch, plan_short_race,
)
from skrand.core.rng import Rng
from skrand.core.rom import LEVELS, reorder_levels
from skrand.core.seeds import GENERATOR_VERSION, format_seed_code


def test_rng_is_pinned():
    # These values define every seed's levels. If they change, the generator
    # version must change too.
    rng = Rng(0)
    assert [rng.next64() for _ in range(3)] == [
        0xE220A8397B1DCDAF, 0x6E789E6AA1B965F4, 0x06C45D188009454F,
    ]


def test_presets():
    assert set(PRESETS) == {"original", "short-race"}


@pytest.mark.parametrize("seed", range(200))
def test_short_race_plan_follows_the_rules(seed):
    contents = plan_short_race(seed)
    assert sorted(contents) == list(range(1, LEVELS + 1))
    first8 = contents[:8]
    assert len(set(first8)) == 8
    for slot, level in enumerate(first8, start=1):
        assert level <= 48
        assert level not in SLOT_EXTRAS and level not in GOLDEN_WINGS
        assert (slot in SET_ENDERS) == (level in SET_ENDERS)
    for slot, level in enumerate(contents, start=1):
        if slot != level:
            assert (slot in SET_ENDERS) == (level in SET_ENDERS)
            assert slot not in SLOT_EXTRAS  # slot extras never get another level
            if level in GOLDEN_WINGS:
                assert slot <= LAST_WINGS_SLOT
    assert contents[48:] == [49, 50, 51, 52, 53]


def test_short_race_plan_is_repeatable_and_varies():
    assert plan_short_race(1234) == plan_short_race(1234)
    assert len({tuple(plan_short_race(s)[:8]) for s in range(20)}) == 20


def _code(seed=0xC0FFEE):
    return format_seed_code(seed)


ROM = build_test_rom()
CRC = next(iter(known_test_roms()))


def _build(seed_code, preset="short-race", crc=CRC):
    return build_patch(seed_code, preset, crc, known_test_roms())


def test_original_preset_changes_nothing():
    built = _build(_code(), "original")
    assert built.moved == []
    assert apply_patch(ROM, built.patch, verify_target=False) == ROM


def test_short_race_patch_matches_the_plan_without_game_bytes():
    built = _build(_code())
    patched = apply_patch(ROM, built.patch, verify_target=False)
    assert patched == reorder_levels(ROM, list(built.contents))
    assert patched != ROM
    assert literal_bytes(built.patch) == 0  # spec story 12: no game data in a patch


def test_the_finished_checksum_is_filled_in_later():
    built = _build(_code())
    assert patch_info(built.patch)[1] == TARGET_CRC_UNKNOWN
    patched = apply_patch(ROM, built.patch, verify_target=False)
    finished = finalize_patch(built.patch, zlib.crc32(patched))
    assert apply_patch(ROM, finished) == patched  # now fully verified


def test_same_seed_same_patch():
    assert _build(_code(42)).patch == _build(_code(42).lower()).patch


def test_patches_are_only_made_for_known_roms():
    with pytest.raises(GenerationError, match="supports"):
        _build(_code(), crc="12345678")


def test_bad_seed_and_old_version_are_refused():
    with pytest.raises(GenerationError, match="is not a seed code"):
        _build("banana")
    with pytest.raises(GenerationError, match="version 0.0.1"):
        _build("0.0.1-00000001")
    assert GENERATOR_VERSION != "0.0.1"


def test_unknown_preset_is_refused():
    with pytest.raises(GenerationError, match="Unknown preset"):
        _build(_code(), "nightmare")
