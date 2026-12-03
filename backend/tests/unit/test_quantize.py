from fractions import Fraction as F

from app.core.quantize import quantize, snap
from app.core.types import Feel, Layout, Note

BEATS = tuple(float(i) for i in range(32))  # 60 bpm: one beat per second, q == seconds


def test_straight_snaps_to_sixteenths():
    assert snap(1.27, Feel.STRAIGHT) == F(5, 4)
    assert snap(0.49, Feel.STRAIGHT) == F(1, 2)


def test_swing_writes_two_thirds_as_an_eighth():
    assert snap(2.66, Feel.SWING) == F(5, 2)
    assert snap(2.05, Feel.SWING) == F(2)
    assert snap(2.9, Feel.SWING) == F(3)


def test_grand_staff_split_and_chords():
    notes = [Note(64, 0.0, 1.0), Note(67, 0.01, 1.0), Note(48, 0.0, 2.0)]
    events = quantize(notes, BEATS, Feel.STRAIGHT, Layout.GRAND_STAFF)
    assert [(e.staff, e.onset, e.duration, e.pitches) for e in events] == [
        (0, F(0), F(1), (64, 67)),
        (1, F(0), F(2), (48,)),
    ]


def test_one_voice_per_staff_truncates_held_notes():
    notes = [Note(72, 0.0, 3.0), Note(74, 1.0, 2.0)]
    events = quantize(notes, BEATS, Feel.STRAIGHT, Layout.TREBLE)
    assert [(e.onset, e.duration) for e in events] == [(F(0), F(1)), (F(1), F(1))]


def test_minimum_duration_is_one_grid_step_and_early_notes_are_dropped():
    notes = [Note(60, -1.0, -0.5), Note(60, 1.0, 1.01)]
    events = quantize(notes, BEATS, Feel.SWING, Layout.TREBLE)
    assert [(e.onset, e.duration) for e in events] == [(F(1), F(1, 2))]
