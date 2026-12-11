"""Seed codes.

A seed code carries the generator version, because a changed algorithm gives
different levels from the same seed. Format: ``<version>-<8 hex digits>``,
for example ``0.1.0-00C0FFEE``.
"""

GENERATOR_VERSION = "0.1.0"
SEED_BITS = 32
_SEED_HEX_DIGITS = SEED_BITS // 4


def format_seed_code(seed: int, version: str = GENERATOR_VERSION) -> str:
    if not 0 <= seed < 2**SEED_BITS:
        raise ValueError(f"seed must fit in {SEED_BITS} bits")
    return f"{version}-{seed:0{_SEED_HEX_DIGITS}X}"


def parse_seed_code(code: str) -> tuple[str, int]:
    """Return ``(version, seed)`` or raise ``ValueError`` for a malformed code."""
    version, separator, digits = code.rpartition("-")
    if not separator or not version or len(digits) != _SEED_HEX_DIGITS:
        raise ValueError(f"malformed seed code: {code!r}")
    try:
        seed = int(digits, 16)
    except ValueError:
        raise ValueError(f"malformed seed code: {code!r}") from None
    return version, seed
