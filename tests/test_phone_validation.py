"""E.164 phone validation backed by libphonenumber.

PHONE validation follows ITU-T E.164 and Google libphonenumber validity metadata
in both Python (``phonenumbers``) and Go (``nyaruka/phonenumbers``). The core
validator rejects digit strings that are not dialable instead of counting digits.

The contract tested here:
- ``phone_e164`` is the strict international validator: a ``+CC...`` number (or a
  ``00CC...`` international-prefix number, normalized to ``+`` before parsing)
  must be a valid number for its country code. It returns False for bare national
  candidates, which cannot be validated without a region.
- ``phone_valid`` is the PHONE entity validator: international candidates go
  through ``phone_e164``; a bare national number with no country code keeps the
  documented regionless fallback (9-15 digits, not an IP or arXiv id), preserving
  existing corpus positives such as ``05.36.49.56.78``.
- The default detector applies the same rules; the Go implementation mirrors
  these cases in ``phone_test.go`` and both are scored on the same corpus.
"""

from __future__ import annotations

import pytest

from pii import Tier1Detector
from pii.validators import VALIDATORS, phone_e164, phone_valid

# Published fiction / test ranges only (NANPA 555-0100..0199, ARCEP 01 99 00,
# Ofcom London 020 7946 0000..0999, Bundesnetzagentur Berlin 030 23125 000..999).
VALID_GROUPED = [
    "+1 202 555 0187",
    "+33 1 99 00 42 68",
    "+44 20 7946 0958",
    "+49 30 23125 042",
]

VALID_COMPACT = [
    "+12025550187",
    "+33199004268",
    "+442079460958",
    "+493023125042",
]

VALID_00_GROUPED = [
    "001 202 555 0187",
    "0033 1 99 00 42 68",
    "0044 20 7946 0958",
    "0049 30 23125 042",
]

VALID_00_COMPACT = [
    "0033199004268",
    "00442079460958",
    "00493023125042",
]

VALID_INTERNATIONAL = VALID_GROUPED + VALID_COMPACT + VALID_00_GROUPED + VALID_00_COMPACT

# Digit strings the old digit-count heuristic accepted but libphonenumber rejects
# as not dialable (unassigned area code/country code, impossible length).
IMPOSSIBLE = [
    "+1 111 111 1111",
    "+1 2345678901234",
    "+999 1234 5678",
    "+33 1 99 00 42 68999",
    "+1234567",
    "+1234567890123456",
]

NON_PHONE_LOOKALIKES = [
    "192.168.1.1",
    "192.168.1.300",
    "2506.12345",
    "2026-06-29",
    "123456",
    "1234567890123456",
]

# Bare national numbers (no country code) cannot be validated region-free. The
# PHONE entity keeps the documented fallback heuristic, and the golden corpus
# includes these synthetic positives.
REGIONLESS_NATIONAL = [
    "05.36.49.56.78",  # ARCEP fiction range, corpus positive
    "01 99 00 12 34",  # same range without the country code
    "000 766 196",  # grouped SIREN-shaped, corpus PHONE positive
]


def _phone_findings(detector: Tier1Detector, text: str) -> list:
    return [f for f in detector.detect(text) if f.entity == "PHONE"]


def test_validators_are_registered() -> None:
    assert VALIDATORS["phone_e164"] is phone_e164
    assert VALIDATORS["phone_valid"] is phone_valid


@pytest.mark.parametrize("number", VALID_INTERNATIONAL)
def test_phone_e164_accepts_valid_international_numbers(number: str) -> None:
    assert phone_e164(number) is True
    assert phone_valid(number) is True
    assert VALIDATORS["phone_e164"](number) is True
    assert VALIDATORS["phone_valid"](number) is True


@pytest.mark.parametrize("number", IMPOSSIBLE + NON_PHONE_LOOKALIKES)
def test_phone_e164_rejects_impossible_and_lookalike_candidates(number: str) -> None:
    assert phone_e164(number) is False
    assert phone_valid(number) is False


def test_phone_e164_rejects_bare_national_numbers() -> None:
    # Strict E.164: a bare national number has no country code to validate.
    for number in REGIONLESS_NATIONAL:
        assert phone_e164(number) is False


def test_phone_valid_keeps_regionless_fallback() -> None:
    # PHONE keeps the heuristic fallback for bare national numbers so the golden
    # corpus positives survive; this is documented as a limitation.
    for number in REGIONLESS_NATIONAL:
        assert phone_valid(number) is True
        assert VALIDATORS["phone_valid"](number) is True
    assert [f.value for f in _phone_findings(Tier1Detector(), "fr line 05.36.49.56.78 ok")] == [
        "05.36.49.56.78"
    ]


@pytest.mark.parametrize("number", VALID_INTERNATIONAL)
def test_detector_finds_valid_international_forms(number: str) -> None:
    found = [f.value for f in _phone_findings(Tier1Detector(), f"Call {number} now.")]
    assert found == [number]


@pytest.mark.parametrize(
    "text",
    [
        "Call +1 111 111 1111 now.",
        "Ref +1 2345678901234 today.",
        "Bogus +999 1234 5678.",
        "Too long +33 1 99 00 42 68999.",
        "Short +1234567 this week.",
        "Huge +1234567890123456 bytes.",
        "See arXiv:2506.12345 for the benchmark.",
        "Tried 192.168.1.300 but it failed.",
        "IP 192.168.1.1 is an address.",
        "The build finished at 2026-06-29 in CI.",
        "Only 42 seats remain in room 204.",
    ],
)
def test_detector_rejects_impossible_and_non_phone_candidates(text: str) -> None:
    assert _phone_findings(Tier1Detector(), text) == []
