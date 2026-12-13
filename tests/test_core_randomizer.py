import pytest

from site_helpers import build_test_rom, known_test_roms
from skrand.core.bps import apply_patch, literal_bytes
from skrand.core.randomizer import (
    GOLDEN_WINGS, LAST_WINGS_SLOT, PRESETS, SET_ENDERS, SLOT_EXTRAS,
    GenerationError, generate, plan_short_race,
)
from skrand.core.rng import Rng
from skrand.core.rom import LEVELS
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


def test_original_preset_changes_nothing():
    rom = build_test_rom()
    result = generate(rom, _code(), "original", known_test_roms())
    assert result.rom == rom
    assert result.moved == []
    assert apply_patch(rom, result.patch) == rom


def test_short_race_patch_rebuilds_the_rom_without_game_bytes():
    rom = build_test_rom()
    result = generate(rom, _code(), "short-race", known_test_roms())
    assert result.rom != rom
    assert apply_patch(rom, result.patch) == result.rom
    assert literal_bytes(result.patch) == 0  # spec story 12: no game data in a patch
    assert {s for s, _ in result.moved} >= set(range(1, 9)) - {l for l in result.contents[:8] if l <= 8}


def test_same_seed_same_rom():
    rom = build_test_rom()
    a = generate(rom, _code(42), "short-race", known_test_roms())
    b = generate(rom, _code(42).lower(), "short-race", known_test_roms())
    assert a.rom == b.rom and a.patch == b.patch


def test_unsupported_rom_is_refused():
    with pytest.raises(GenerationError, match="not one Locksmith supports"):
        generate(build_test_rom(), _code(), "short-race")


def test_bad_seed_and_old_version_are_refused():
    rom, known = build_test_rom(), known_test_roms()
    with pytest.raises(GenerationError, match="is not a seed code"):
        generate(rom, "banana", "short-race", known)
    with pytest.raises(GenerationError, match="version 0.0.1"):
        generate(rom, "0.0.1-00000001", "short-race", known)
    assert GENERATOR_VERSION != "0.0.1"


def test_unknown_preset_is_refused():
    with pytest.raises(GenerationError, match="Unknown preset"):
        generate(build_test_rom(), _code(), "nightmare", known_test_roms())
