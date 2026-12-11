"""Mesen label files (.mlb): the project's knowledge base.

Each line is ``TYPE:ADDRESS[-END]:NAME[:COMMENT]``. This tool uses two types:

    P   program ROM, addressed by program ROM offset (p:NNNN, no header)
    R   CPU RAM, $0000-$07FF

A label with a range (``P:5CEC-5D20:EnemyPtrLoTable``) marks data: the
disassembler shows it as bytes and the trace never decodes it. A single-address
P label marks code (an entry point the trace starts from). One-byte data is
written as a range whose start and end are equal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
TYPES = {"P", "R"}


class LabelError(ValueError):
    pass


@dataclass(frozen=True)
class Label:
    type: str
    start: int
    end: int | None  # None for a single-address (code) label
    name: str
    comment: str = ""

    @property
    def is_range(self) -> bool:
        return self.end is not None

    @property
    def last(self) -> int:
        return self.end if self.end is not None else self.start

    def contains(self, address: int) -> bool:
        return self.start <= address <= self.last

    def to_line(self) -> str:
        where = f"{self.start:04X}" if self.end is None else f"{self.start:04X}-{self.end:04X}"
        line = f"{self.type}:{where}:{self.name}"
        if self.comment:
            line += ":" + self.comment.replace("\n", "\\n")
        return line


def parse_line(line: str, number: int = 0) -> Label | None:
    text = line.rstrip("\r\n")
    if not text.strip() or text.lstrip().startswith("#"):
        return None
    parts = text.split(":", 3)
    if len(parts) < 3:
        raise LabelError(f"line {number}: expected TYPE:ADDRESS:NAME, got {text!r}")
    kind, where, name = parts[0], parts[1], parts[2]
    comment = parts[3].replace("\\n", "\n") if len(parts) == 4 else ""
    if kind not in TYPES:
        raise LabelError(f"line {number}: unsupported label type {kind!r}")
    if not _NAME.match(name):
        raise LabelError(f"line {number}: {name!r} is not a valid label name")
    try:
        if "-" in where:
            a, b = where.split("-", 1)
            start, end = int(a, 16), int(b, 16)
            if end < start:
                raise LabelError(f"line {number}: range ends before it starts")
        else:
            start, end = int(where, 16), None
    except ValueError:
        raise LabelError(f"line {number}: bad address {where!r}") from None
    return Label(kind, start, end, name, comment)


@dataclass
class LabelFile:
    labels: list[Label] = field(default_factory=list)
    path: Path | None = None

    @classmethod
    def load(cls, path: str | Path) -> "LabelFile":
        p = Path(path)
        labels = []
        for number, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            label = parse_line(line, number)
            if label is not None:
                labels.append(label)
        return cls(labels, p)

    def save(self, path: str | Path | None = None) -> None:
        target = Path(path) if path else self.path
        if target is None:
            raise LabelError("no path to save to")
        ordered = sorted(self.labels, key=lambda l: (l.type, l.start, l.last))
        target.write_text("".join(l.to_line() + "\n" for l in ordered), encoding="utf-8")

    # Lookup ---------------------------------------------------------------

    def prg(self) -> list[Label]:
        return [l for l in self.labels if l.type == "P"]

    def at(self, kind: str, address: int) -> list[Label]:
        return [l for l in self.labels if l.type == kind and l.contains(address)]

    def name_at(self, kind: str, address: int) -> str | None:
        """Name of a label starting exactly at the address (code or range start)."""
        for l in self.labels:
            if l.type == kind and l.start == address:
                return l.name
        return None

    def data_range_at(self, prg: int) -> Label | None:
        for l in self.labels:
            if l.type == "P" and l.is_range and l.contains(prg):
                return l
        return None

    def code_entries(self) -> list[int]:
        return [l.start for l in self.labels if l.type == "P" and not l.is_range]

    def find(self, text: str) -> list[Label]:
        t = text.lower()
        return [l for l in self.labels if t in l.name.lower() or t in l.comment.lower()]

    # Editing ----------------------------------------------------------------

    def add(self, label: Label) -> list[str]:
        """Add a label. Refuses a duplicate name; returns overlap warnings."""
        if any(l.name == label.name for l in self.labels):
            raise LabelError(f"a label named {label.name} already exists")
        if any(l.type == label.type and l.start == label.start and
               l.is_range == label.is_range for l in self.labels):
            raise LabelError(f"{label.type}:{label.start:04X} already has a label")
        warnings = [
            f"overlaps {l.name} ({l.to_line().split(':', 2)[1]})"
            for l in self.labels
            if l.type == label.type and l.is_range and label.is_range
            and l.start <= label.last and label.start <= l.last
        ]
        self.labels.append(label)
        return warnings

    def problems(self) -> list[str]:
        """Duplicate names and overlapping ranges."""
        out = []
        seen: dict[str, Label] = {}
        for l in self.labels:
            if l.name in seen:
                out.append(f"duplicate name {l.name}")
            seen[l.name] = l
        ranges = sorted((l for l in self.labels if l.is_range), key=lambda l: (l.type, l.start))
        for a, b in zip(ranges, ranges[1:]):
            if a.type == b.type and b.start <= a.last:
                out.append(f"{a.name} and {b.name} overlap")
        for l in self.labels:
            if l.type == "P" and l.last >= 0x8000:
                out.append(f"{l.name} is past the end of program ROM")
        return out
