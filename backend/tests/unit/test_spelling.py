import pytest

from app.core.spelling import estimate_key, key_label, pitch_name, spell
from app.core.types import Key

C_MAJOR = Key(0, "major", 0)
E_FLAT_MAJOR = Key(3, "major", -3)
D_MINOR = Key(2, "minor", -1)
A_MAJOR = Key(9, "major", 3)


@pytest.mark.parametrize(
    ("pc", "key", "expected"),
    [
        (10, C_MAJOR, ("B", -1)),  # flat seven, not A#
        (6, C_MAJOR, ("F", 1)),  # sharp four
        (3, E_FLAT_MAJOR, ("E", -1)),  # tonic
        (8, E_FLAT_MAJOR, ("A", -1)),  # diatonic
        (1, D_MINOR, ("C", 1)),  # leading tone
        (1, A_MAJOR, ("C", 1)),  # diatonic C#
    ],
)
def test_spell(pc, key, expected):
    assert spell(pc, key) == expected


def test_pitch_name_octaves_handle_enharmonic_boundaries():
    assert pitch_name(60, C_MAJOR) == "C4"
    assert pitch_name(58, E_FLAT_MAJOR) == "B-3"
    assert pitch_name(71, Key(6, "major", -6)) == "C-5"  # Cb in Gb major is B4 sounding


def test_estimate_key_from_scale():
    e_flat_scale = [63, 65, 67, 68, 70, 72, 74]
    key = estimate_key((p, 2.0 if p in (63, 70) else 1.0) for p in e_flat_scale)
    assert (key.tonic_pc, key.mode, key.fifths) == (3, "major", -3)
    assert key_label(key) == "E♭ major"


def test_estimate_key_empty_defaults_to_c_major():
    assert estimate_key([]) == C_MAJOR
