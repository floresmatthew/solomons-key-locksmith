---
name: solomons-key-rom-peek
description: >
  How to research the Solomon's Key (NES) ROM with sk-rom-peek: reading bytes,
  disassembling 6502 code, finding every reference to an address, tracing
  reachable code, and recording findings in the Mesen label file. Use whenever
  inspecting the ROM or answering a question about how the game stores or
  handles something. Covers the address forms, the ways a naive byte search or
  linear disassembly misleads on this ROM, and why "no references found" never
  proves an address is unused.
---

# Researching the ROM with sk-rom-peek

Use `sk-rom-peek` for every read, search and disassembly instead of one-off
Python. If it can't answer a question, extend the tool (logic in
`tools/rom-peek/src/skpeek/`, with a test in `tools/rom-peek/tests/`) rather
than writing a scratch script. `pip install -e ".[dev]"` at the repo root
installs the `sk-rom-peek` command along with the website.

```bash
sk-rom-peek --rom <file.nes> <command> ...      # or set SK_ROM once
```

The label file `docs/rom/solomons_key_us.mlb` and `docs/rom/research.json` load
by default from anywhere in the repo. **Start from `docs/rom/rom_map.md`**,
which maps a topic to where to begin, and `docs/rom/rom_reference.md`, which
holds what is already known (level format, constellations, tilesets, colours,
bonus rooms, item flags) and the open questions. When you had to search to find
something, add a row to `rom_map.md`; when you confirm or correct a fact, update
`rom_reference.md` in the same change as the label. When a finding changes a
user story or a design decision, update `docs/spec.md` too.

**The ROM is never committed, copied into the repo, or pasted into docs.** Quote
a few bytes in a label comment or a doc when they explain a finding; never dump
whole tables or routines.

## The machine

Solomon's Key is mapper 3 (CNROM): 32 KB of program ROM always at CPU
$8000-$FFFF, with no program bank switching, and 32 KB of graphics in four 8 KB
banks the program switches between. So every program address has exactly one
CPU address, and there are no far calls or bank tracking to worry about.

## Address forms

| Form | Meaning | Where it appears |
|---|---|---|
| `$XXXX` | CPU address; $8000-$FFFF is program ROM, below is RAM and registers | disassembly, emulator |
| `0xNNNN` | file offset including the 16-byte header | the public ROM maps (Frøland, Data Crystal) |
| `p:NNNN` | program ROM offset without the header | Mesen label files |

`$8000` = `p:0000` = `0x0010`. `sk-rom-peek addr <address>` converts without a ROM.
Bare hex is refused because it is ambiguous.

## Commands

| Command | Use |
|---|---|
| `info` | header, mapper, CRC32 and SHA-1 with and without the header, vectors |
| `addr <a>` | convert address forms |
| `read <a> [--length N] [--format hex\|python]` | raw bytes, with the labels they fall in |
| `find "<hex>"` | byte pattern; `??` matches any byte |
| `disasm <a> [--count N \| --routine] [--max N]` | disassembly; labeled data shows as `.db` |
| `find-refs <a> [--reach N] [--stride N]` | every reference, graded (below) |
| `trace` | code reachable from the vectors, unresolved jumps, conflicts, gaps |
| `label <a>`, `find-label <text>` | look up the knowledge base |
| `add-label <a>[-<end>] <Name> [--comment ...]` | record a finding |
| `check-labels` | duplicate names, overlapping ranges |
| `level <n\|all> [--code 1C-1F] [--no-grid]` | a level as the loaders build it: tile grid, header, items with hidden and in-block flags, enemies, the level's handler (seal, Bomb Jack, masks) |

`--routine` decodes until the routine plausibly ends and always says why it
stopped. If it prints `INCOMPLETE`, the routine continues past what you saw; do
not reason about its ending from that listing.

## Four ways this ROM misleads

### 1. Data decodes as convincing code

The level tables, pointer tables and graphics masks sit in program ROM, and any
byte string decodes as *something*. A listing that fills with `BRK`,
undocumented opcodes (shown as `.db` with a note) or branches to odd places is
probably data. Check with `read`, and when you confirm a table, label it as a
range so `disasm` and `trace` stop decoding it.

### 2. Split pointer tables have no slack

The level data is reached through split tables: 53 low bytes, then 53 high
bytes straight after (`EnemyPtrLoTable`/`EnemyPtrHiTable`,
`ItemPtrLoTable`/`ItemPtrHiTable`). The demon mirror tables do the same with 16
and 17 entries. An index past the end of the low table silently reads the high
table, and past that, the next data. Nothing crashes, so a wrong length looks
fine in play. Size a table from where the next thing starts, work out the full
range of its index (including values only edited data could produce), and label
it as a range.

### 3. References a byte search cannot find

A branch stores a displacement, not an address, so `find` will never find a
routine reached only by a branch. Split tables store an address as two bytes
far apart. Use `find-refs`, which covers `JSR`, `JMP`, `JMP (ind)`, branches,
absolute and zero-page operands, indexed operands within `--reach`, 16-bit
pointers, and split pointers at strides 16, 17 and 53 (add more with `--stride`).

### 4. Routines that read the bytes after their own call

Some NES games put arguments right after a `JSR` and have the routine skip
them. If a listing goes to garbage right after a `JSR`, disassemble the routine
and check whether it pulls its return address. If it skips a fixed number of
bytes, add it to `inline_args` in `docs/rom/research.json` with the byte count;
`disasm` and `trace` then skip those bytes.

Solomon's Key has one such routine: `JumpTableAfterCall` ($8EA9) takes an index
in A and jumps through the table of 16-bit addresses after its `JSR`, so it never
returns. It is in `no_return`, which stops the listing at the call. Read the table
after a call with `read`; its targets are only found by reading it, not by `trace`.

The game also runs as tasks: `JSR SwitchTask` ($8DB4) returns into another task
with carry set, so the `BCS` after it always branches and the bytes after the
`BCS` may be data. Much of the game is entered by stack switches, which is why
`trace` reaches only a few KB.

## Grading and the confidence rule

`find-refs` grades every code hit against the trace: **confirmed** (starts on a
traced instruction), **discarded** (mid-instruction, or inside labeled data),
**UNVERIFIED** (not reached by the trace; read it yourself). Pointers grade the
other way: inside labeled data is the **likely** case.

**A null result is not proof.** Static search cannot see jumps through a pointer
built at run time, computed addresses, or what the graphics chip reads. The
trace lists every `JMP (ind)` it could not follow; until those are resolved,
"unreached" means "not explained yet", not "dead". When you work out a jump
table, add it to `pointer_tables` in `research.json` with its reasoning in the
label comment.

Static analysis proposes; the emulator decides. For anything costly to get
wrong (reusing space, declaring code dead, changing how a table is read),
confirm with a breakpoint in Mesen and write the result in the label comment or
`docs/rom/rom_map.md`, so it is never worked out twice.

## Recording findings

The label file is the knowledge base; keep it describing the unmodified ROM.

- **Code:** a single address. Internal jump targets keep a plain
  `L_XXXX` name; a meaningful point inside one routine gets
  `L_XXXX_Description`; a routine called from elsewhere gets a PascalCase verb
  phrase (`LoadLevelBlocks`, `DrawConstellationPicture`).
- **Data and RAM:** `[Maybe]PurposeType`, for example `EnemyPtrLoTable`,
  `LevelBlockData`, `CurrentLevelIndex`, `MaybeTimerSpeed`. `Maybe` is the only
  marker of doubt in a name; say more in the comment.
- **Comments:** short lowercase notes joined by semicolons, naming the code
  addresses that show it (`read at $C1A0 and $C2F4; indexed by level - 1`).
  Say where a fact came from: a public ROM map, the old editor, or this
  project's own disassembly or emulator check.
- One-byte data is a range with equal ends (`P:388F-388F`), because a single
  address means code.

Run `check-labels` after adding labels, and the tests (`python -m pytest`)
after changing the tool.

## Recipes

**Understand a routine:** `disasm '$C123' --routine`, then `find-refs '$C123'`.

**Who reads a table:** `find-refs` on its first address with `--reach` set to
its length, since an indexed read names the base, not the entry.

**Who uses a RAM variable:** `find-refs '$0042' --reach 16`. How far X or Y
actually ranges is not known from the listing; those are leads, not findings.

**Is this space free?** Never conclude it from a run of `$00` or `$FF`. Check
`trace`, `find-refs`, the labels and an emulator breakpoint first.

## Open research (from the project spec)

1. The level loader, and how the hidden and in-block flags work for the key.
2. What sends the player to the bonus room after a constellation sign, and which
   room the time and space pages come from.
3. Where each set's colour (palette) is chosen.
4. How the seal and Bomb Jack positions are tied to their levels.
5. Dana's movement and block rules, and enemy behaviour, for the solver.
