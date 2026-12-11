# Solomon's Key ROM peek

Research tools for the NES game Solomon's Key, built to support
[Locksmith](https://github.com/floresmatthew/solomons-key-locksmith), a level
editor and randomizer. They read, search and disassemble the ROM, find every
reference to an address (including the ones a byte search misses), trace which
code is reachable, and keep what is learned in a Mesen label file.

No ROM is included. Use your own copy.

## Install

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

No dependencies beyond Python 3.11 or later.

## Use

```
export SK_ROM=/path/to/your/solomons-key.nes
sk-rom-peek info
sk-rom-peek addr 0x5CFC                    # ROM-map file offset -> $DCEC, p:5CEC
sk-rom-peek disasm '$C000' --routine
sk-rom-peek find-refs '$EA1C' --reach 53
sk-rom-peek trace
sk-rom-peek add-label '$C123' LoadLevel --comment "reads ItemPtrLoTable at $C130"
```

Run from the repo root so `labels/solomons_key_us.mlb` and
`labels/research.json` load automatically. Quote `$` addresses in the shell.

Addresses can be written three ways: `$XXXX` (CPU), `0xNNNN` (file offset with the
16-byte header, as the public ROM maps use) or `p:NNNN` (program ROM offset, as
Mesen label files use).

## With Claude

`.claude/skills/solomons-key-rom-peek/SKILL.md` teaches Claude to use these tools,
the ways this ROM misleads a naive reading, and how to record findings. With
Claude Code, open the repo and ask a research question; the skill and
`CLAUDE.md` load automatically.

## Credits

The method (a research tool plus a skill, a label file as the knowledge base, and
the "static analysis proposes, the emulator decides" rule) follows jdharms'
[NES Open tools](https://github.com/jdharms/nes-open-tools). This is an
independent implementation for Solomon's Key; no code is copied from that
project. ROM layout facts come from Kai E. Frøland's ROM map and the Data
Crystal ROM map.
