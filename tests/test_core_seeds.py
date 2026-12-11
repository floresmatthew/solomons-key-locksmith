import pytest

from skrand.core.seeds import GENERATOR_VERSION, format_seed_code, parse_seed_code


def test_format_pads_to_eight_upper_case_hex_digits():
    assert format_seed_code(0xC0FFEE) == f"{GENERATOR_VERSION}-00C0FFEE"


def test_round_trip():
    assert parse_seed_code(format_seed_code(12345, "2.0.1")) == ("2.0.1", 12345)


@pytest.mark.parametrize("seed", [-1, 2**32])
def test_format_rejects_out_of_range_seeds(seed):
    with pytest.raises(ValueError):
        format_seed_code(seed)


@pytest.mark.parametrize("code", ["", "x", "0.1.0-", "0.1.0-ZZZZZZZZ", "0.1.0-1234567", "-00000001"])
def test_parse_rejects_malformed_codes(code):
    with pytest.raises(ValueError):
        parse_seed_code(code)
