"""A tiny hand-assembled mapper 3 ROM, so tests never need the real game.

Layout (CPU addresses):

    $8000  SEI
    $8001  JSR $8010
    $8004  JSR $80A9
    $8007  JMP $8007            ; spin
    $8010  LDA #$05
    $8012  BEQ $8017            ; the only reference to $8017 is this branch
    $8014  STA $0200
    $8017  RTS
    $8020  JMP ($0300)          ; NMI handler: an indirect jump the trace cannot follow
    $8030  .db $17,$80,$A9,$80,0,0,0,0   ; TestPtrTable (labeled data): two pointers
    $8040  LDX #$20             ; IRQ handler. Bytes $8041-$8043 read "20 A9 80",
    $8042  LDA #$80             ; which looks like JSR $80A9 but is mid-instruction
    $8044  RTS
    $8050  LDA #$01             ; UncalledRoutine: only a label leads here
    $8052  RTS
    $80A9  RTS

Vectors: NMI $8020, RESET $8000, IRQ $8040. Everything else is $FF.
"""

HEADER = b"NES\x1a" + bytes([2, 4, 0x30, 0x00]) + bytes(8)

CODE = {
    0x8000: [0x78, 0x20, 0x10, 0x80, 0x20, 0xA9, 0x80, 0x4C, 0x07, 0x80],
    0x8010: [0xA9, 0x05, 0xF0, 0x03, 0x8D, 0x00, 0x02, 0x60],
    0x8020: [0x6C, 0x00, 0x03],
    0x8030: [0x17, 0x80, 0xA9, 0x80, 0x00, 0x00, 0x00, 0x00],
    0x8040: [0xA2, 0x20, 0xA9, 0x80, 0x60],
    0x8050: [0xA9, 0x01, 0x60],
    0x80A9: [0x60],
    0xFFFA: [0x20, 0x80, 0x00, 0x80, 0x40, 0x80],
}

LABELS = """\
P:0030-0037:TestPtrTable:two pointers for the tests
P:0050:UncalledRoutine
R:0200:TestFlag
"""


def build() -> bytes:
    prg = bytearray([0xFF] * 0x8000)
    for cpu, data in CODE.items():
        prg[cpu - 0x8000:cpu - 0x8000 + len(data)] = bytes(data)
    chr_rom = bytes(0x8000)
    return HEADER + bytes(prg) + chr_rom
