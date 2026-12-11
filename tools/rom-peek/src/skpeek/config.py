"""Research facts the tools need that a label file cannot hold.

Kept in ``research.json`` next to the label file, so every finding is shared:

    {
      "inline_args": {"$C123": 2},     # routines that read N bytes after their JSR
      "no_return": ["$C456"],          # routines that never return to their caller
      "pointer_tables": [              # confirmed jump tables, as split lo/hi tables
        {"name": "StateHandlers", "lo": "$C800", "hi": "$C808", "count": 8}
      ]
    }

Only add an entry after confirming it in the disassembly (a routine that adjusts
its own return address, a table whose entries are all real code).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from skpeek.rom import parse_address


@dataclass(frozen=True)
class PointerTable:
    name: str
    lo: int  # prg offset
    hi: int  # prg offset
    count: int


@dataclass
class Research:
    inline_args: dict[int, int] = field(default_factory=dict)  # cpu -> byte count
    no_return: set[int] = field(default_factory=set)  # cpu
    pointer_tables: list[PointerTable] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path | None) -> "Research":
        if path is None or not Path(path).exists():
            return cls()
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        inline = {parse_address(k).cpu: int(v) for k, v in raw.get("inline_args", {}).items()}
        no_return = {parse_address(a).cpu for a in raw.get("no_return", [])}
        tables = [
            PointerTable(
                t["name"], parse_address(t["lo"]).prg, parse_address(t["hi"]).prg, int(t["count"])
            )
            for t in raw.get("pointer_tables", [])
        ]
        return cls(inline, no_return, tables)
