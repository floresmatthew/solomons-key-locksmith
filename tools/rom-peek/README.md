# sk-rom-peek

Research tools for the Solomon's Key ROM, part of Locksmith. They read, search and
disassemble the ROM, find every reference to an address (including the ones a byte
search misses), trace which code is reachable, and keep what is learned in the
Mesen label file in [`docs/rom`](../../docs/rom).

No ROM is included. Use your own copy, for example in the repo's `roms/` folder,
which git ignores.

## Install

From the repo root, `pip install -e ".[dev]"` installs the `sk-rom-peek` command
along with the website. No dependencies beyond Python 3.11 or later.

## Use

```
export SK_ROM="roms/Solomon's Key (USA).nes" # PowerShell: $env:SK_ROM = "roms\Solomon's Key (USA).nes"
sk-rom-peek info
sk-rom-peek addr 0x5CFC                      # ROM-map file offset -> $DCEC, p:5CEC
sk-rom-peek disasm '$C000' --routine
sk-rom-peek find-refs '$EA1C' --reach 53
sk-rom-peek trace
sk-rom-peek level 4                          # blocks, items and flags as the game loads them
sk-rom-peek level all --code 1C-1F           # every constellation sign
sk-rom-peek add-label '$C123' LoadLevel --comment "reads ItemPtrLoTable at $C130"
```

`docs/rom/solomons_key_us.mlb` and `docs/rom/research.json` load automatically from
anywhere in the repo. Quote `$` addresses in the shell.

Addresses can be written three ways: `$XXXX` (CPU), `0xNNNN` (file offset with the
16-byte header, as the public ROM maps use) or `p:NNNN` (program ROM offset, as
Mesen label files use).

## With Claude

The `solomons-key-rom-peek` skill (`.claude/skills/` at the repo root) teaches
Claude to use these tools, the ways this ROM misleads a naive reading, and how to
record findings. With Claude Code, open the repo and ask a research question.

## Layout

- `src/skpeek/`: one module per concern (ROM loading, opcodes, labels,
  disassembly, trace, references, level decoding, CLI).
- `tests/`: tests against the hand-built ROM in `tests/romkit.py`; run with
  `python -m pytest` from the repo root.

## Credits

The method (a research tool plus a skill, a label file as the knowledge base, and
the "static analysis proposes, the emulator decides" rule) follows jdharms'
[NES Open tools](https://github.com/jdharms/nes-open-tools). This is an
independent implementation for Solomon's Key; no code is copied from that project.
ROM layout facts come from Kai E. Frøland's ROM map and the Data Crystal ROM map.
