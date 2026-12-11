"""Decoding and listing 6502 code, aware of labels and known data."""

from __future__ import annotations

from dataclasses import dataclass, field

from skpeek.config import Research
from skpeek.labels import LabelFile
from skpeek.opcodes import BRANCHES, OPCODES, Opcode, format_operand
from skpeek.rom import Rom

PRG_SIZE = 0x8000


@dataclass(frozen=True)
class Instruction:
    prg: int
    op: Opcode | None  # None for an undocumented opcode
    raw: bytes

    @property
    def size(self) -> int:
        return len(self.raw)

    @property
    def cpu(self) -> int:
        return Rom.prg_to_cpu(self.prg)

    @property
    def operand(self) -> int | None:
        if self.op is None or self.op.size == 1:
            return None
        if self.op.size == 2:
            return self.raw[1]
        return self.raw[1] | (self.raw[2] << 8)

    @property
    def target(self) -> int | None:
        """Address the instruction names: branch destination or 16-bit operand."""
        if self.op is None:
            return None
        if self.op.mode == "rel":
            offset = self.raw[1] - 256 if self.raw[1] >= 128 else self.raw[1]
            return (self.cpu + 2 + offset) & 0xFFFF
        if self.op.mode in ("abs", "absx", "absy", "ind"):
            return self.operand
        if self.op.mode in ("zp", "zpx", "zpy", "indx", "indy"):
            return self.operand
        return None


def decode(prg: bytes, at: int) -> Instruction | None:
    """Decode one instruction. None if it would run past the end of program ROM."""
    if not 0 <= at < len(prg):
        return None
    op = OPCODES.get(prg[at])
    size = op.size if op else 1
    if at + size > len(prg):
        return None
    return Instruction(at, op, bytes(prg[at:at + size]))


def _target_text(ins: Instruction, labels: LabelFile | None) -> str:
    op = ins.op
    text = format_operand(op, ins.operand, ins.target)
    if labels is None or ins.target is None or op.mode in ("imm",):
        return text
    name = None
    t = ins.target
    if t >= 0x8000:
        name = labels.name_at("P", t - 0x8000)
    elif op.mode not in ("rel",):
        name = labels.name_at("R", t)
    return f"{name}[{text}]" if name else text


@dataclass
class Row:
    prg: int
    raw: bytes
    text: str
    label: str | None = None
    note: str = ""

    def render(self) -> str:
        head = f"{Rom.prg_to_cpu(self.prg):04X}"
        lines = []
        if self.label:
            lines.append(f"{self.label}:")
        hexes = " ".join(f"{b:02X}" for b in self.raw)
        line = f"${head}  {hexes:<9} {self.text}"
        if self.note:
            line += f"   ; {self.note}"
        lines.append(line)
        return "\n".join(lines)


@dataclass
class Listing:
    rows: list[Row] = field(default_factory=list)
    stop_reason: str = ""
    incomplete: bool = False

    def render(self) -> str:
        out = [r.render() for r in self.rows]
        if self.stop_reason:
            out.append(f"; stopped: {self.stop_reason}")
        if self.incomplete:
            out.append("; INCOMPLETE: the output cap was reached; the routine continues past this")
        return "\n".join(out)


def _data_rows(rom: Rom, start: int, end: int, budget: int) -> list[Row]:
    rows = []
    p = start
    while p <= end and len(rows) < budget:
        chunk = rom.prg[p:min(end + 1, p + 8)]
        rows.append(Row(p, b"", ".db " + ", ".join(f"${b:02X}" for b in chunk)))
        p += len(chunk)
    return rows


def disassemble(
    rom: Rom,
    start: int,
    *,
    labels: LabelFile | None = None,
    research: Research | None = None,
    count: int | None = None,
    routine: bool = False,
    max_rows: int = 200,
    use_ranges: bool = True,
    use_inline: bool = True,
) -> Listing:
    """List from ``start`` (a program ROM offset).

    With ``routine``, decode until the routine plausibly ends: a terminator with
    no forward branch still pending, a call that never returns, or the start of
    a labeled data range. Always says why it stopped.
    """
    research = research or Research()
    listing = Listing()
    p = start
    furthest_branch = -1
    emitted = 0

    def label_for(at: int) -> str | None:
        return labels.name_at("P", at) if labels else None

    while True:
        if count is not None and emitted >= count:
            listing.stop_reason = f"{count} instructions listed"
            return listing
        if len(listing.rows) >= max_rows:
            listing.incomplete = True
            return listing
        if p >= PRG_SIZE:
            listing.stop_reason = "end of program ROM"
            return listing

        data = labels.data_range_at(p) if (labels and use_ranges) else None
        if data is not None:
            if routine and p != start:
                listing.stop_reason = f"ran into data range {data.name}"
                return listing
            rows = _data_rows(rom, p, data.last, max_rows - len(listing.rows))
            if rows:
                rows[0].label = data.name
                if data.comment:
                    rows[0].note = data.comment
            listing.rows.extend(rows)
            p = data.last + 1
            emitted += 1
            continue

        ins = decode(rom.prg, p)
        if ins is None:
            listing.stop_reason = "instruction runs past the end of program ROM"
            return listing
        if ins.op is None:
            listing.rows.append(Row(p, ins.raw, f".db ${ins.raw[0]:02X}", label_for(p),
                                    "undocumented opcode: probably data"))
            if routine:
                listing.stop_reason = "undocumented opcode (probably data, not code)"
                return listing
            p += 1
            emitted += 1
            continue

        op = ins.op
        listing.rows.append(Row(p, ins.raw, f"{op.mnemonic} {_target_text(ins, labels)}".rstrip(),
                                label_for(p)))
        emitted += 1
        p += ins.size

        if op.mnemonic in BRANCHES and ins.target is not None and ins.target >= 0x8000:
            furthest_branch = max(furthest_branch, ins.target - 0x8000)

        if op.mnemonic == "JSR" and ins.target is not None:
            skip = research.inline_args.get(ins.target, 0) if use_inline else 0
            if skip:
                args = rom.prg[p:p + skip]
                listing.rows.append(Row(p, bytes(args), ".db " + ", ".join(f"${b:02X}" for b in args),
                                        None, "inline arguments"))
                p += skip
            if ins.target in research.no_return:
                listing.stop_reason = f"call to ${ins.target:04X}, which never returns"
                return listing

        if op.mnemonic == "BRK" and routine:
            listing.stop_reason = "BRK (probably data, not code)"
            return listing

        if routine and op.mnemonic in ("RTS", "RTI", "JMP") and furthest_branch < p:
            listing.stop_reason = f"{op.mnemonic} with no forward branch pending"
            return listing
