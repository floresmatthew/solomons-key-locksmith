"""sk-rom-peek: targeted reads, searches and disassembly of a Solomon's Key ROM."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from skpeek.config import Research
from skpeek.disasm import disassemble
from skpeek.labels import Label, LabelError, LabelFile
from skpeek.level import BREAKABLE, LEVELS, SOLID, decode_level, position, render
from skpeek.refs import LIMITS, find_refs
from skpeek.rom import AddressError, Rom, parse_address
from skpeek.trace import coverage, trace

DEFAULT_LABELS = Path("docs/rom/solomons_key_us.mlb")


def find_default_labels(start: Path | None = None) -> Path | None:
    """The repo's label file, found from the current folder or any folder above it."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        candidate = folder / DEFAULT_LABELS
        if candidate.exists():
            return candidate
    return None


def _labels_path(args) -> Path | None:
    if args.labels:
        return Path(args.labels)
    env = os.environ.get("SK_LABELS")
    if env:
        return Path(env)
    return find_default_labels()


def _load(args, need_rom: bool = True):
    rom = None
    if need_rom:
        path = args.rom or os.environ.get("SK_ROM")
        if not path:
            sys.exit("no ROM given: pass --rom <file.nes> or set SK_ROM")
        rom = Rom.load(path)
    lpath = _labels_path(args)
    labels = LabelFile.load(lpath) if lpath and lpath.exists() else LabelFile(path=lpath)
    rpath = Path(args.research) if args.research else (
        lpath.parent / "research.json" if lpath else None)
    return rom, labels, Research.load(rpath)


def cmd_info(args):
    rom, labels, _ = _load(args)
    h = rom.header
    print(f"program ROM: {h.prg_size // 1024} KB, graphics ROM: {h.chr_size // 1024} KB, "
          f"mapper {h.mapper}, {'vertical' if h.vertical_mirroring else 'horizontal'} mirroring")
    if h.mapper != 3:
        print("warning: Solomon's Key is mapper 3 (CNROM); this ROM may be something else")
    for name, value in rom.checksums().items():
        print(f"{name:24} {value}")
    for name, cpu in rom.vectors().items():
        label = labels.name_at("P", cpu - 0x8000) if cpu >= 0x8000 else None
        print(f"{name:6} vector -> ${cpu:04X}" + (f" {label}" if label else ""))


def cmd_addr(args):
    print(parse_address(args.address).describe())


def cmd_read(args):
    rom, labels, _ = _load(args)
    a = parse_address(args.address)
    if a.prg is None:
        sys.exit("read takes a program ROM address ($8000-$FFFF, 0x10-0x800F or p:NNNN)")
    data = rom.prg[a.prg:a.prg + args.length]
    if args.format == "python":
        print("bytes([" + ", ".join(f"0x{b:02X}" for b in data) + "])")
        return
    for i in range(0, len(data), 16):
        chunk = data[i:i + 16]
        p = a.prg + i
        print(f"${Rom.prg_to_cpu(p):04X} 0x{Rom.prg_to_file(p):04X}  "
              + " ".join(f"{b:02X}" for b in chunk))
    hits = {l.name for p in range(a.prg, a.prg + len(data)) for l in labels.at("P", p)}
    if hits:
        print("; inside labels: " + ", ".join(sorted(hits)))


def cmd_find(args):
    rom, labels, _ = _load(args)
    tokens = args.pattern.replace(",", " ").split()
    pattern = [None if t in ("??", "?") else int(t, 16) for t in tokens]
    n = len(pattern)
    found = 0
    for p in range(len(rom.prg) - n + 1):
        if all(v is None or rom.prg[p + i] == v for i, v in enumerate(pattern)):
            where = labels.at("P", p)
            tag = f"  ({', '.join(l.name for l in where)})" if where else ""
            print(f"${Rom.prg_to_cpu(p):04X}  0x{Rom.prg_to_file(p):04X}{tag}")
            found += 1
    if not found:
        print("no matches. A byte search cannot find branch targets or split pointers; "
              "use find-refs for references.")


def cmd_disasm(args):
    rom, labels, research = _load(args)
    a = parse_address(args.address)
    if a.prg is None:
        sys.exit("disasm takes a program ROM address")
    listing = disassemble(
        rom, a.prg, labels=labels, research=research,
        count=None if args.routine else args.count, routine=args.routine,
        max_rows=args.max, use_ranges=not args.no_data_ranges,
        use_inline=not args.no_inline_args,
    )
    print(listing.render())


def cmd_find_refs(args):
    rom, labels, research = _load(args)
    a = parse_address(args.address)
    result = trace(rom, labels, research)
    strides = tuple(args.stride) if args.stride else (16, 17, 53)
    refs = find_refs(rom, a, result, labels, reach=args.reach, strides=strides)
    print(f"references to {a.describe()}")
    for r in refs:
        print(r.render())
    real = [r for r in refs if not r.status.startswith("discarded")]
    if not real:
        print("none found.")
        print(LIMITS)


def cmd_trace(args):
    rom, labels, research = _load(args)
    result = trace(rom, labels, research)
    cov = coverage(result, labels)
    print("roots: " + "; ".join(result.roots))
    print(f"code reached from the vectors: {cov.code} bytes")
    print(f"code reached only from labels (uncalled): {cov.uncalled} bytes")
    print(f"labeled data: {cov.data} bytes")
    print(f"code inside labeled data (conflict): {cov.conflict} bytes")
    print(f"neither: {sum(g[1] for g in cov.gaps)} bytes in {len(cov.gaps)} gaps")
    if result.unresolved:
        print("\nunresolved control flow:")
        for u in result.unresolved:
            print("  " + u)
    if result.conflicts:
        print("\nconflicts:")
        for c in result.conflicts[: args.max_conflicts]:
            print("  " + c)
        if len(result.conflicts) > args.max_conflicts:
            print(f"  ... {len(result.conflicts) - args.max_conflicts} more")
    print(f"\nlargest gaps (first {args.gaps}):")
    for start, length in cov.gaps[: args.gaps]:
        print(f"  ${Rom.prg_to_cpu(start):04X}-${Rom.prg_to_cpu(start + length - 1):04X}"
              f"  {length} bytes")


def cmd_level(args):
    rom, _, _ = _load(args)
    numbers = range(1, LEVELS + 1) if args.number == "all" else [int(args.number)]
    for n in numbers:
        level = decode_level(rom, n)
        if args.code:
            low, _, high = args.code.partition("-")
            lo, hi = int(low, 16), int(high or low, 16)
            hits = [p for p in level.placed if lo <= p.base <= hi]
            for p in hits:
                under = {SOLID: "solid", BREAKABLE: "breakable"}.get(p.block_under, "")
                bits = p.flags() + ([f"mask: {under}"] if under else [])
                print(f"level {n:2}: ${p.code:02X} at {position(p.pos)}"
                      + (f" [{', '.join(bits)}]" if bits else "") + f"  <- {p.source}")
            continue
        print(render(level, grid=not args.no_grid))
        if len(numbers) > 1:
            print()


def cmd_label(args):
    _, labels, _ = _load(args, need_rom=False)
    a = parse_address(args.address)
    kind, value = ("R", a.ram) if a.ram is not None else ("P", a.prg)
    found = labels.at(kind, value)
    if not found:
        print("no label")
    for l in found:
        print(l.to_line())


def cmd_find_label(args):
    _, labels, _ = _load(args, need_rom=False)
    for l in labels.find(args.text):
        print(l.to_line())


def cmd_add_label(args):
    _, labels, _ = _load(args, need_rom=False)
    if labels.path is None:
        sys.exit("no label file: pass --labels <file.mlb>")
    first, _, last = args.address.partition("-")
    a = parse_address(first)
    kind, start = ("R", a.ram) if a.ram is not None else ("P", a.prg)
    end = None
    if last:
        b = parse_address(last if last[0] in "$0p" else f"${last}")
        end = b.ram if b.ram is not None else b.prg
    try:
        warnings = labels.add(Label(kind, start, end, args.name, args.comment or ""))
    except LabelError as error:
        sys.exit(str(error))
    labels.save()
    for w in warnings:
        print("warning: " + w)
    print("added " + labels.labels[-1].to_line())


def cmd_check_labels(args):
    _, labels, _ = _load(args, need_rom=False)
    problems = labels.problems()
    for p in problems:
        print(p)
    print(f"{len(labels.labels)} labels, {len(problems)} problems")
    sys.exit(1 if problems else 0)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="sk-rom-peek", description=__doc__)
    ap.add_argument("--rom", help="ROM file (or set SK_ROM)")
    ap.add_argument("--labels", help=f"Mesen label file (or SK_LABELS; default {DEFAULT_LABELS})")
    ap.add_argument("--research", help="research.json (default: next to the label file)")
    sub = ap.add_subparsers(dest="command", required=True)

    s = sub.add_parser("info", help="header, checksums and vectors")
    s.set_defaults(func=cmd_info)
    s = sub.add_parser("addr", help="convert between $CPU, 0xFILE and p:PRG (no ROM needed)")
    s.add_argument("address")
    s.set_defaults(func=cmd_addr)
    s = sub.add_parser("read", help="raw bytes")
    s.add_argument("address")
    s.add_argument("--length", type=int, default=16)
    s.add_argument("--format", choices=["hex", "python"], default="hex")
    s.set_defaults(func=cmd_read)
    s = sub.add_parser("find", help="byte pattern search, ?? matches any byte")
    s.add_argument("pattern")
    s.set_defaults(func=cmd_find)
    s = sub.add_parser("disasm", help="disassemble")
    s.add_argument("address")
    s.add_argument("--count", type=int, default=20)
    s.add_argument("--routine", action="store_true", help="decode until the routine ends")
    s.add_argument("--max", type=int, default=200)
    s.add_argument("--no-data-ranges", action="store_true")
    s.add_argument("--no-inline-args", action="store_true")
    s.set_defaults(func=cmd_disasm)
    s = sub.add_parser("find-refs", help="every reference to an address, graded")
    s.add_argument("address")
    s.add_argument("--reach", type=int, default=0, help="also indexed bases up to N bytes below")
    s.add_argument("--stride", type=int, action="append",
                   help="split lo/hi table distance to try (repeatable; default 16, 17, 53)")
    s.set_defaults(func=cmd_find_refs)
    s = sub.add_parser("trace", help="reachable code, unresolved jumps, conflicts and gaps")
    s.add_argument("--gaps", type=int, default=15)
    s.add_argument("--max-conflicts", type=int, default=40)
    s.set_defaults(func=cmd_trace)
    s = sub.add_parser("level", help="decode a level as the game's loaders build it")
    s.add_argument("number", help="1-53, or all")
    s.add_argument("--code", help="only list items whose base code (flags removed) is in "
                                  "this hex range, e.g. 1C-1F")
    s.add_argument("--no-grid", action="store_true")
    s.set_defaults(func=cmd_level)
    s = sub.add_parser("label", help="the label at an address")
    s.add_argument("address")
    s.set_defaults(func=cmd_label)
    s = sub.add_parser("find-label", help="search label names and comments")
    s.add_argument("text")
    s.set_defaults(func=cmd_find_label)
    s = sub.add_parser("add-label", help="add a label to the label file")
    s.add_argument("address", help="an address, or START-END for data")
    s.add_argument("name")
    s.add_argument("--comment")
    s.set_defaults(func=cmd_add_label)
    s = sub.add_parser("check-labels", help="duplicate names and overlapping ranges")
    s.set_defaults(func=cmd_check_labels)
    return ap


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (AddressError, LabelError, ValueError, FileNotFoundError) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
