"""The 151 official 6502 opcodes.

Anything not in OPCODES is an undocumented opcode. Solomon's Key is not known to
use any, so decoding one is treated as a sign of data, not code.
"""

from __future__ import annotations

from dataclasses import dataclass

# Addressing modes and their operand sizes.
MODE_SIZE = {
    "imp": 0, "acc": 0, "imm": 1, "zp": 1, "zpx": 1, "zpy": 1,
    "rel": 1, "indx": 1, "indy": 1, "abs": 2, "absx": 2, "absy": 2, "ind": 2,
}

BRANCHES = {"BCC", "BCS", "BEQ", "BMI", "BNE", "BPL", "BVC", "BVS"}
# Instructions after which execution does not fall through.
TERMINATORS = {"RTS", "RTI", "JMP", "BRK"}


@dataclass(frozen=True)
class Opcode:
    mnemonic: str
    mode: str

    @property
    def size(self) -> int:
        return 1 + MODE_SIZE[self.mode]


def _build() -> dict[int, Opcode]:
    table: dict[int, Opcode] = {}

    # Group one: aaa bbb 01. bbb picks the addressing mode.
    group1_modes = ["indx", "zp", "imm", "abs", "indy", "zpx", "absy", "absx"]
    group1 = {"ORA": 0x00, "AND": 0x20, "EOR": 0x40, "ADC": 0x60,
              "STA": 0x80, "LDA": 0xA0, "CMP": 0xC0, "SBC": 0xE0}
    for name, base in group1.items():
        for bbb, mode in enumerate(group1_modes):
            if name == "STA" and mode == "imm":
                continue  # $89 is not an official opcode
            table[base | (bbb << 2) | 1] = Opcode(name, mode)

    explicit = {
        # Shifts and rotates
        0x0A: ("ASL", "acc"), 0x06: ("ASL", "zp"), 0x16: ("ASL", "zpx"),
        0x0E: ("ASL", "abs"), 0x1E: ("ASL", "absx"),
        0x4A: ("LSR", "acc"), 0x46: ("LSR", "zp"), 0x56: ("LSR", "zpx"),
        0x4E: ("LSR", "abs"), 0x5E: ("LSR", "absx"),
        0x2A: ("ROL", "acc"), 0x26: ("ROL", "zp"), 0x36: ("ROL", "zpx"),
        0x2E: ("ROL", "abs"), 0x3E: ("ROL", "absx"),
        0x6A: ("ROR", "acc"), 0x66: ("ROR", "zp"), 0x76: ("ROR", "zpx"),
        0x6E: ("ROR", "abs"), 0x7E: ("ROR", "absx"),
        # Increments and decrements
        0xE6: ("INC", "zp"), 0xF6: ("INC", "zpx"), 0xEE: ("INC", "abs"), 0xFE: ("INC", "absx"),
        0xC6: ("DEC", "zp"), 0xD6: ("DEC", "zpx"), 0xCE: ("DEC", "abs"), 0xDE: ("DEC", "absx"),
        0xE8: ("INX", "imp"), 0xC8: ("INY", "imp"), 0xCA: ("DEX", "imp"), 0x88: ("DEY", "imp"),
        # Loads and stores for X and Y
        0xA2: ("LDX", "imm"), 0xA6: ("LDX", "zp"), 0xB6: ("LDX", "zpy"),
        0xAE: ("LDX", "abs"), 0xBE: ("LDX", "absy"),
        0xA0: ("LDY", "imm"), 0xA4: ("LDY", "zp"), 0xB4: ("LDY", "zpx"),
        0xAC: ("LDY", "abs"), 0xBC: ("LDY", "absx"),
        0x86: ("STX", "zp"), 0x96: ("STX", "zpy"), 0x8E: ("STX", "abs"),
        0x84: ("STY", "zp"), 0x94: ("STY", "zpx"), 0x8C: ("STY", "abs"),
        # Compares
        0xE0: ("CPX", "imm"), 0xE4: ("CPX", "zp"), 0xEC: ("CPX", "abs"),
        0xC0: ("CPY", "imm"), 0xC4: ("CPY", "zp"), 0xCC: ("CPY", "abs"),
        0x24: ("BIT", "zp"), 0x2C: ("BIT", "abs"),
        # Branches
        0x10: ("BPL", "rel"), 0x30: ("BMI", "rel"), 0x50: ("BVC", "rel"), 0x70: ("BVS", "rel"),
        0x90: ("BCC", "rel"), 0xB0: ("BCS", "rel"), 0xD0: ("BNE", "rel"), 0xF0: ("BEQ", "rel"),
        # Jumps and returns
        0x4C: ("JMP", "abs"), 0x6C: ("JMP", "ind"), 0x20: ("JSR", "abs"),
        0x60: ("RTS", "imp"), 0x40: ("RTI", "imp"), 0x00: ("BRK", "imp"),
        # Flags
        0x18: ("CLC", "imp"), 0x38: ("SEC", "imp"), 0x58: ("CLI", "imp"), 0x78: ("SEI", "imp"),
        0xB8: ("CLV", "imp"), 0xD8: ("CLD", "imp"), 0xF8: ("SED", "imp"),
        # Stack and transfers
        0x48: ("PHA", "imp"), 0x68: ("PLA", "imp"), 0x08: ("PHP", "imp"), 0x28: ("PLP", "imp"),
        0xAA: ("TAX", "imp"), 0xA8: ("TAY", "imp"), 0xBA: ("TSX", "imp"),
        0x8A: ("TXA", "imp"), 0x9A: ("TXS", "imp"), 0x98: ("TYA", "imp"),
        0xEA: ("NOP", "imp"),
    }
    for code, (name, mode) in explicit.items():
        assert code not in table, hex(code)
        table[code] = Opcode(name, mode)
    return table


OPCODES: dict[int, Opcode] = _build()
assert len(OPCODES) == 151, len(OPCODES)


def format_operand(op: Opcode, operand: int | None, target: int | None) -> str:
    """Assembly operand text. ``target`` is the resolved address for branches."""
    m = op.mode
    if m in ("imp",):
        return ""
    if m == "acc":
        return "A"
    if m == "imm":
        return f"#${operand:02X}"
    if m == "rel":
        return f"${target:04X}"
    if m == "zp":
        return f"${operand:02X}"
    if m == "zpx":
        return f"${operand:02X},X"
    if m == "zpy":
        return f"${operand:02X},Y"
    if m == "indx":
        return f"(${operand:02X},X)"
    if m == "indy":
        return f"(${operand:02X}),Y"
    if m == "abs":
        return f"${operand:04X}"
    if m == "absx":
        return f"${operand:04X},X"
    if m == "absy":
        return f"${operand:04X},Y"
    if m == "ind":
        return f"(${operand:04X})"
    raise ValueError(m)
