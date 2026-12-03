from app.core.monophonic import to_monophonic
from app.core.types import MonoRule, Note


def test_highest_wins_within_chord_window_and_lines_never_overlap():
    notes = [
        Note(60, 0.00, 1.0, 90),
        Note(67, 0.02, 1.0, 50),  # same attack, higher -> wins for HIGHEST
        Note(62, 0.50, 1.0, 80),  # next attack cuts the previous note
    ]
    line = to_monophonic(notes, MonoRule.HIGHEST)
    assert [n.pitch for n in line] == [67, 62]
    assert line[0].offset == 0.50


def test_loudest_wins_for_bass():
    notes = [Note(40, 0.0, 0.5, 100), Note(52, 0.01, 0.5, 40)]  # 52 is a harmonic
    assert [n.pitch for n in to_monophonic(notes, MonoRule.LOUDEST)] == [40]


def test_empty_input():
    assert to_monophonic([], MonoRule.HIGHEST) == []
