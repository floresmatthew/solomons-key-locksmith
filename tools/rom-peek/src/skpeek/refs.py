"""Finding references to an address, including the ones a byte search misses.

Covers JSR, JMP, JMP (indirect), relative branches (stored as a displacement, so
no byte pattern finds them), absolute and zero-page data operands, indexed
operands that can reach the target, 16-bit pointers, and pointers split into
separate low-byte and high-byte tables (the form this game's level tables use).

Every hit is graded against the trace:

    confirmed    starts on a traced instruction
    discarded    mid-instruction, or inside a labeled data range (for code refs)
    UNVERIFIED   not reached by the trace; read it yourself

Pointers are graded the other way round: inside a labeled data range is the
likely case.
"""

from __future__ import annotations

from dataclasses import dataclass

from skpeek.disasm import decode
from skpeek.labels import LabelFile
from skpeek.opcodes import BRANCHES, OPCODES
from skpeek.rom import Address, Rom
from skpeek.trace import TraceResult

PRG_SIZE = 0x8000
ABS_MODES = {"abs", "absx", "absy", "ind"}
ZP_MODES = {"zp", "zpx", "zpy", "indx", "indy"}
INDEXED = {"absx", "absy", "zpx", "zpy", "indy"}

LIMITS = (
    "A null result is not proof the address is unused. Static search cannot see: "
    "indirect jumps through a pointer built at run time (JMP ($nn) with RAM operands), "
    "addresses computed at run time, split pointer tables with a stride not tried here, "
    "or data the PPU reads directly (graphics). Confirm anything that matters with an "
    "emulator breakpoint and record the result."
)


@dataclass(frozen=True)
class Ref:
    prg: int
    kind: str
    text: str
    status: str

    def render(self) -> str:
        return f"${Rom.prg_to_cpu(self.prg):04X}  {self.kind:<9} {self.text:<28} {self.status}"


def _grade_code(prg: int, trace: TraceResult, labels: LabelFile | None) -> str:
    data = labels.data_range_at(prg) if labels else None
    if data is not None:
        return f"discarded (inside data range {data.name})"
    if trace.is_start(prg):
        return "confirmed" + (" (uncalled code)" if prg in trace.uncalled else "")
    if trace.is_code(prg):
        return "discarded (mid-instruction)"
    return "UNVERIFIED (not reached by the trace)"


def _grade_pointer(prg: int, trace: TraceResult, labels: LabelFile | None) -> str:
    data = labels.data_range_at(prg) if labels else None
    if data is not None:
        return f"likely (inside data range {data.name})"
    if trace.is_code(prg):
        return "discarded (inside traced code)"
    return "possible (unlabeled bytes)"


def _grade_split(lo_at: int, hi_at: int, trace: TraceResult,
                 labels: LabelFile | None) -> str | None:
    """Grade a split pointer by where both halves sit. None means drop it."""
    if trace.is_code(lo_at) or trace.is_code(hi_at):
        return None
    lo_range = labels.data_range_at(lo_at) if labels else None
    hi_range = labels.data_range_at(hi_at) if labels else None
    if lo_range and hi_range and lo_range is not hi_range:
        return f"likely ({lo_range.name} / {hi_range.name})"
    if lo_range or hi_range:
        return "possible (one half in labeled data)"
    return "possible (unlabeled bytes)"


def find_refs(rom: Rom, target: Address, trace: TraceResult, labels: LabelFile | None = None,
              reach: int = 0, strides: tuple[int, ...] = (16, 17, 53)) -> list[Ref]:
    t = target.cpu
    is_ram = target.ram is not None
    refs: list[Ref] = []
    operand_sites: set[int] = set()

    for p in range(PRG_SIZE):
        op = OPCODES.get(rom.prg[p])
        if op is None or p + op.size > PRG_SIZE:
            continue
        ins = decode(rom.prg, p)
        hit = False
        kind = ""
        if op.mnemonic in BRANCHES and not is_ram:
            hit = ins.target == t
            kind = "branch"
        elif op.mode in ABS_MODES or (is_ram and t < 0x100 and op.mode in ZP_MODES):
            v = ins.operand
            low = t - (reach if op.mode in INDEXED else 0)
            hit = low <= v <= t
            if op.mnemonic == "JSR":
                kind = "call"
            elif op.mnemonic == "JMP":
                kind = "jump" if op.mode == "abs" else "indirect"
            else:
                kind = "data" if v == t else f"indexed+{t - v}"
        if hit:
            text = f"{op.mnemonic} " + _operand(ins)
            refs.append(Ref(p, kind, text, _grade_code(p, trace, labels)))
            operand_sites.update(range(p + 1, p + op.size))

    if not is_ram:
        lo, hi = t & 0xFF, t >> 8
        for p in range(PRG_SIZE - 1):
            if p in operand_sites:
                continue
            if rom.prg[p] == lo and rom.prg[p + 1] == hi:
                refs.append(Ref(p, "pointer", f".dw ${t:04X}", _grade_pointer(p, trace, labels)))
        for stride in strides:
            for p in range(PRG_SIZE - stride):
                if stride > 1 and rom.prg[p] == lo and rom.prg[p + stride] == hi:
                    status = _grade_split(p, p + stride, trace, labels)
                    if status is not None:
                        refs.append(Ref(p, f"split/{stride}", f"lo here, hi at +{stride}", status))
    refs.sort(key=lambda r: (r.status.startswith("discarded"), r.prg))
    return refs


def _operand(ins) -> str:
    from skpeek.opcodes import format_operand

    return format_operand(ins.op, ins.operand, ins.target)
