"""Presets and the level plans they produce (spec: Randomizer page, story 3).

``generate`` is the whole job the browser runs: check the ROM, plan the levels
from the seed, write the patched ROM and its BPS patch.
"""

from __future__ import annotations

from dataclasses import dataclass

from skrand.core import bps
from skrand.core.rng import Rng
from skrand.core.rom import LEVELS, KnownRom, check_rom, reorder_levels
from skrand.core.seeds import GENERATOR_VERSION, parse_seed_code

PLAYABLE = range(1, 49)  # levels 49-53 are the special rooms
SET_ENDERS = frozenset(range(4, 49, 4))  # hold a constellation sign
# Extras the game attaches to the slot, not the level (per-level handlers), so
# these levels would lose them if moved (story 3).
SLOT_EXTRAS = frozenset({9, 13, 17, 19, 20, 21, 29, 30, 38, 39, 46, 47})
# Golden wings skip five rooms, which would jump past the first 8 levels.
GOLDEN_WINGS = frozenset({7, 15, 23, 31, 39})
SHORT_RACE_SLOTS = 8
LAST_WINGS_SLOT = 42  # wings in slot 42 lead to slot 48, the last regular level


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    description: str


PRESETS: dict[str, Preset] = {
    "original": Preset(
        "original",
        "Original game",
        "No changes: all 53 levels in their original order, colors, tilesets and seals.",
    ),
    "short-race": Preset(
        "short-race",
        "Short race",
        "Levels 1-8 are picked at random from the game's own levels. "
        "Everything else is as in the original.",
    ),
}


class GenerationError(ValueError):
    """The ROM, seed or preset cannot be used; the message is shown to the player."""


def _candidate(level: int) -> bool:
    return level not in SLOT_EXTRAS and level not in GOLDEN_WINGS


def plan_short_race(seed: int) -> list[int]:
    """Return ``contents``: ``contents[slot - 1]`` is the level placed in that slot.

    Slots 1-8 get 8 different levels picked from levels 1-48, leaving out levels
    with slot extras or golden wings. Slots 4 and 8 get levels that end a set, so
    the constellation sign stays where story 4 needs it. The levels they replace
    move into the slots that were emptied, keeping their own kind (set ender or
    not), so every level appears exactly once.
    """
    rng = Rng(seed)
    regular = [n for n in PLAYABLE if _candidate(n) and n not in SET_ENDERS]
    enders = [n for n in PLAYABLE if _candidate(n) and n in SET_ENDERS]
    regular_slots = [s for s in range(1, SHORT_RACE_SLOTS + 1) if s not in SET_ENDERS]
    ender_slots = [s for s in range(1, SHORT_RACE_SLOTS + 1) if s in SET_ENDERS]

    for _ in range(1000):
        chosen = dict(zip(regular_slots, rng.sample(regular, len(regular_slots))))
        chosen.update(zip(ender_slots, rng.sample(enders, len(ender_slots))))
        contents = list(range(1, LEVELS + 1))
        for slot, level in chosen.items():
            contents[slot - 1] = level
        picked = set(chosen.values())
        displaced = [n for n in range(1, SHORT_RACE_SLOTS + 1) if n not in picked]
        emptied = sorted(n for n in picked if n > SHORT_RACE_SLOTS)
        ok = True
        for is_ender in (False, True):
            going = [n for n in displaced if (n in SET_ENDERS) == is_ender]
            free = rng.shuffled([n for n in emptied if (n in SET_ENDERS) == is_ender])
            # Golden wings first, into a slot from which the skip stays in the game.
            going.sort(key=lambda n: n not in GOLDEN_WINGS)
            for level in going:
                fits = [s for s in free if level not in GOLDEN_WINGS or s <= LAST_WINGS_SLOT]
                if not fits:
                    ok = False
                    break
                slot = fits[0]
                free.remove(slot)
                contents[slot - 1] = level
        if ok:
            return contents
    raise GenerationError("Could not place the levels for this seed.")  # pragma: no cover


@dataclass(frozen=True)
class Generated:
    seed_code: str
    preset: str
    rom: bytes
    patch: bytes
    contents: tuple[int, ...]  # contents[slot - 1] = original level in that slot

    @property
    def moved(self) -> list[tuple[int, int]]:
        """(slot, original level) for every slot whose level changed."""
        return [(s, l) for s, l in enumerate(self.contents, start=1) if s != l]


def generate(
    rom: bytes,
    seed_code: str,
    preset: str,
    known_roms: dict[str, KnownRom] | None = None,
) -> Generated:
    check = check_rom(rom, known_roms)
    if not check.supported:
        raise GenerationError(" ".join(check.problems) or "This ROM is not supported.")
    try:
        version, seed = parse_seed_code(seed_code.strip().upper())
    except ValueError:
        raise GenerationError(f"{seed_code!r} is not a seed code.") from None
    if version != GENERATOR_VERSION:
        raise GenerationError(
            f"This seed was made by randomizer version {version}; "
            f"this site runs version {GENERATOR_VERSION}."
        )
    if preset not in PRESETS:
        raise GenerationError(f"Unknown preset {preset!r}.")

    if preset == "short-race":
        contents = plan_short_race(seed)
    else:
        contents = list(range(1, LEVELS + 1))
    patched = reorder_levels(rom, contents)
    return Generated(
        seed_code=f"{version}-{seed:08X}",
        preset=preset,
        rom=patched,
        patch=bps.create_patch(rom, patched),
        contents=tuple(contents),
    )
