"""Recursive-descent trace: which bytes are reachable code.

Starts from the NMI, RESET and IRQ vectors and any confirmed pointer tables,
follows JSR, JMP and both sides of every branch, and stops at RTS, RTI and
indirect jumps it cannot resolve. A second pass starts from the code labels the
main pass never reached; what only they reach is reported as "uncalled" (dead
code, or code behind a pointer nobody has found yet).

A byte the trace does not reach is a question, not proof of anything.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from skpeek.config import Research
from skpeek.disasm import decode
from skpeek.labels import LabelFile
from skpeek.opcodes import BRANCHES
from skpeek.rom import Rom

PRG_SIZE = 0x8000


@dataclass
class TraceResult:
    starts: set[int] = field(default_factory=set)      # instruction starts (prg)
    owner: dict[int, int] = field(default_factory=dict)  # byte -> instruction start
    uncalled: set[int] = field(default_factory=set)    # bytes only label roots reach
    conflicts: list[str] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)
    roots: list[str] = field(default_factory=list)

    def is_code(self, prg: int) -> bool:
        return prg in self.owner

    def is_start(self, prg: int) -> bool:
        return prg in self.starts


def _walk(rom: Rom, labels: LabelFile | None, research: Research, entry: int,
          origin: str, result: TraceResult, pending: list, mark_uncalled: bool) -> None:
    p = entry
    while True:
        if p >= PRG_SIZE:
            result.conflicts.append(f"code runs off the end of program ROM (from {origin})")
            return
        if p in result.starts:
            return  # already traced from here
        if p in result.owner:
            result.conflicts.append(
                f"${Rom.prg_to_cpu(p):04X}: entered mid-instruction "
                f"(inside ${Rom.prg_to_cpu(result.owner[p]):04X}), from {origin}"
            )
            return
        data = labels.data_range_at(p) if labels else None
        if data is not None:
            result.conflicts.append(
                f"${Rom.prg_to_cpu(p):04X}: code runs into data range {data.name}, from {origin}"
            )
            return
        ins = decode(rom.prg, p)
        if ins is None:
            result.conflicts.append(f"${Rom.prg_to_cpu(p):04X}: instruction runs past the end")
            return
        if ins.op is None:
            result.conflicts.append(
                f"${Rom.prg_to_cpu(p):04X}: undocumented opcode ${ins.raw[0]:02X}, from {origin}"
            )
            return
        for b in range(p, p + ins.size):
            if b in result.owner:
                result.conflicts.append(
                    f"${Rom.prg_to_cpu(p):04X}: instruction overlaps one at "
                    f"${Rom.prg_to_cpu(result.owner[b]):04X}"
                )
            result.owner[b] = p
            if mark_uncalled:
                result.uncalled.add(b)
        result.starts.add(p)

        name = ins.op.mnemonic
        here = f"${ins.cpu:04X}"
        if name == "BRK":
            result.conflicts.append(f"{here}: BRK reached, from {origin} (probably data)")
            return
        if name in ("RTS", "RTI"):
            return
        target = ins.target
        if name == "JMP" and ins.op.mode == "ind":
            result.unresolved.append(f"{here}: JMP (${target:04X}), reached from {origin}")
            return
        if name in ("JMP", "JSR") or name in BRANCHES:
            if target is not None and target >= 0x8000:
                pending.append((target - 0x8000, f"{here} {name}"))
            elif target is not None:
                result.unresolved.append(f"{here}: {name} into RAM at ${target:04X}")
        if name == "JMP":
            return
        p += ins.size
        if name == "JSR" and target is not None:
            skip = research.inline_args.get(target, 0)
            for b in range(p, p + skip):
                result.owner[b] = p - ins.size
            p += skip
            if target in research.no_return:
                return


def trace(rom: Rom, labels: LabelFile | None = None, research: Research | None = None,
          use_labels: bool = True) -> TraceResult:
    research = research or Research()
    result = TraceResult()
    pending: list[tuple[int, str]] = []

    for name, cpu in rom.vectors().items():
        if cpu >= 0x8000:
            pending.append((cpu - 0x8000, f"{name} vector"))
            result.roots.append(f"{name} vector -> ${cpu:04X}")
        else:
            result.unresolved.append(f"{name} vector points into RAM at ${cpu:04X}")
    for table in research.pointer_tables:
        for i in range(table.count):
            cpu = rom.prg[table.lo + i] | (rom.prg[table.hi + i] << 8)
            if cpu >= 0x8000:
                pending.append((cpu - 0x8000, f"{table.name}[{i}]"))
        result.roots.append(f"pointer table {table.name} ({table.count} entries)")

    while pending:
        entry, origin = pending.pop()
        _walk(rom, labels, research, entry, origin, result, pending, False)

    if labels is not None and use_labels:
        for entry in labels.code_entries():
            if entry not in result.starts and entry < PRG_SIZE:
                pending.append((entry, f"label {labels.name_at('P', entry)}"))
                while pending:
                    e, origin = pending.pop()
                    _walk(rom, labels, research, e, origin, result, pending, True)
    return result


@dataclass
class Coverage:
    code: int
    uncalled: int
    data: int
    conflict: int
    gaps: list[tuple[int, int]]  # (start prg, length), largest first


def coverage(result: TraceResult, labels: LabelFile | None) -> Coverage:
    data_bytes = set()
    if labels:
        for l in labels.prg():
            if l.is_range:
                data_bytes.update(range(l.start, min(l.last, PRG_SIZE - 1) + 1))
    code = set(result.owner) - result.uncalled
    conflict = (code | result.uncalled) & data_bytes
    known = code | result.uncalled | data_bytes
    gaps = []
    p = 0
    while p < PRG_SIZE:
        if p in known:
            p += 1
            continue
        s = p
        while p < PRG_SIZE and p not in known:
            p += 1
        gaps.append((s, p - s))
    gaps.sort(key=lambda g: -g[1])
    return Coverage(len(code), len(result.uncalled), len(data_bytes), len(conflict), gaps)
