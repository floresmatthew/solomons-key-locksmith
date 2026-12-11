import pytest

import romkit
from skpeek.disasm import decode, disassemble
from skpeek.labels import Label, LabelError, LabelFile
from skpeek.opcodes import OPCODES
from skpeek.refs import find_refs
from skpeek.rom import AddressError, Rom, parse_address
from skpeek.trace import coverage


# Opcodes ---------------------------------------------------------------------

def test_there_are_151_official_opcodes():
    assert len(OPCODES) == 151


@pytest.mark.parametrize(
    "code, mnemonic, mode",
    [(0x69, "ADC", "imm"), (0x71, "ADC", "indy"), (0x9D, "STA", "absx"), (0xB6, "LDX", "zpy"),
     (0x6C, "JMP", "ind"), (0xBC, "LDY", "absx"), (0x96, "STX", "zpy"), (0x24, "BIT", "zp")],
)
def test_spot_check_opcodes(code, mnemonic, mode):
    assert (OPCODES[code].mnemonic, OPCODES[code].mode) == (mnemonic, mode)


@pytest.mark.parametrize("code", [0x89, 0x80, 0x17, 0xFF, 0x02, 0x1A])
def test_undocumented_opcodes_are_absent(code):
    assert code not in OPCODES


# Addresses and the ROM --------------------------------------------------------

def test_address_forms_agree():
    cpu = parse_address("$DCEC")
    assert cpu.prg == 0x5CEC
    assert parse_address("0x5CFC").prg == 0x5CEC  # ROM map's enemy pointer table
    assert parse_address("p:5CEC").prg == 0x5CEC
    assert parse_address("$0200").ram == 0x0200


@pytest.mark.parametrize("text", ["5CFC", "0x0005", "0x8010", "p:8000", "$zz"])
def test_bad_addresses_are_refused(text):
    with pytest.raises(AddressError):
        parse_address(text)


def test_rom_header_and_vectors(rom):
    assert rom.header.mapper == 3
    assert rom.vectors() == {"NMI": 0x8020, "RESET": 0x8000, "IRQ": 0x8040}
    assert set(rom.checksums()) == {
        "crc32 (whole file)", "crc32 (without header)",
        "sha1 (whole file)", "sha1 (without header)",
    }


def test_rom_rejects_wrong_files():
    with pytest.raises(ValueError):
        Rom(b"not a rom" + bytes(100))
    with pytest.raises(ValueError):
        Rom(romkit.build()[:-1])


# Labels ----------------------------------------------------------------------

def test_label_file_round_trip(labels, tmp_path):
    out = tmp_path / "copy.mlb"
    labels.save(out)
    again = LabelFile.load(out)
    assert [l.to_line() for l in again.labels] == [l.to_line() for l in labels.labels]
    assert labels.data_range_at(0x33).name == "TestPtrTable"
    assert labels.code_entries() == [0x50]


def test_label_rules(labels):
    with pytest.raises(LabelError):
        labels.add(Label("P", 0x60, None, "UncalledRoutine"))
    warnings = labels.add(Label("P", 0x34, 0x3F, "Overlapping"))
    assert warnings and "TestPtrTable" in warnings[0]
    assert any("overlap" in p for p in labels.problems())


# Disassembly -----------------------------------------------------------------

def test_decode_resolves_branch_targets(rom):
    ins = decode(rom.prg, 0x12)
    assert ins.op.mnemonic == "BEQ" and ins.target == 0x8017


def test_routine_listing_stops_at_the_real_end(rom, labels):
    listing = disassemble(rom, 0x10, labels=labels, routine=True)
    assert [r.text.split()[0] for r in listing.rows] == ["LDA", "BEQ", "STA", "RTS"]
    assert "no forward branch pending" in listing.stop_reason
    assert "TestFlag[$0200]" in listing.render()


def test_labeled_data_is_shown_as_bytes(rom, labels):
    listing = disassemble(rom, 0x30, labels=labels, count=1)
    assert listing.rows[0].text.startswith(".db $17, $80, $A9, $80")
    assert listing.rows[0].label == "TestPtrTable"


def test_output_cap_is_reported(rom, labels):
    listing = disassemble(rom, 0x1000, labels=labels, max_rows=5)
    assert listing.incomplete and "INCOMPLETE" in listing.render()


# Trace -----------------------------------------------------------------------

def test_trace_reaches_vector_code_and_reports_the_indirect_jump(traced):
    assert traced.is_start(0x17)  # reached only through the branch
    assert traced.is_start(0xA9)
    assert any("JMP ($0300)" in u for u in traced.unresolved)
    assert traced.conflicts == []


def test_code_only_a_label_reaches_is_uncalled(traced, labels):
    assert traced.is_start(0x50)
    assert set(range(0x50, 0x53)) <= traced.uncalled
    cov = coverage(traced, labels)
    assert cov.uncalled == 3 and cov.data == 8 and cov.conflict == 0


# References ------------------------------------------------------------------

def _by_kind(refs):
    return {(r.prg, r.kind): r.status for r in refs}


def test_branch_only_reference_is_found(rom, traced, labels):
    refs = _by_kind(find_refs(rom, parse_address("$8017"), traced, labels))
    assert refs[(0x12, "branch")] == "confirmed"
    assert refs[(0x30, "pointer")].startswith("likely")


def test_mid_instruction_lookalike_is_discarded(rom, traced, labels):
    refs = _by_kind(find_refs(rom, parse_address("$80A9"), traced, labels))
    assert refs[(0x04, "call")] == "confirmed"
    assert refs[(0x41, "call")] == "discarded (mid-instruction)"
    assert refs[(0x32, "pointer")].startswith("likely")


def test_ram_references(rom, traced, labels):
    refs = _by_kind(find_refs(rom, parse_address("$0200"), traced, labels))
    assert refs[(0x14, "data")] == "confirmed"
    reach = _by_kind(find_refs(rom, parse_address("$0205"), traced, labels, reach=8))
    assert (0x14, "data") not in reach  # STA $0200 is not indexed, so it cannot reach


def test_split_pointer_tables(rom, traced, labels):
    prg = bytearray(rom.prg)
    prg[0x6000] = 0x17       # low byte of $8017
    prg[0x6000 + 53] = 0x80  # high byte, 53 entries later, like the level tables
    data = romkit.HEADER + bytes(prg) + rom.chr
    refs = _by_kind(find_refs(Rom(data), parse_address("$8017"), traced, labels))
    assert (0x6000, "split/53") in refs


def test_split_pointer_with_a_half_inside_code_is_dropped(rom, traced, labels):
    # $8032 holds $A9 and $8043 (17 bytes on) holds $80, but $8043 is the
    # operand of LDA #$80, so this is not a split pointer to $80A9.
    refs = _by_kind(find_refs(rom, parse_address("$80A9"), traced, labels))
    assert (0x32, "split/17") not in refs
