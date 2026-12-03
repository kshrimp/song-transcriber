import pytest

from app.core.timegrid import beat_to_time, build_grid, tempo_bpm, time_to_beat
from app.core.types import RawBeats


def test_bar_one_starts_at_first_downbeat_when_nothing_precedes_it():
    beats = tuple(1.0 + 0.5 * i for i in range(16))
    grid = build_grid(RawBeats(beats, beats[::4]), beats_per_bar=4)
    assert grid.beat_times == beats


def test_pickup_beats_are_kept_by_prepending_a_whole_bar():
    # One pickup beat at 0.5, first downbeat at 1.0.
    beats = tuple(0.5 + 0.5 * i for i in range(10))
    grid = build_grid(RawBeats(beats, (1.0, 3.0)), beats_per_bar=4)
    assert grid.beat_times[4] == 1.0  # bar 2 starts at the detected downbeat
    assert grid.beat_times[3] == 0.5  # the pickup beat is the detected one
    assert grid.beat_times[:3] == pytest.approx((-1.0, -0.5, 0.0))  # extrapolated
    assert len(grid.beat_times) == 4 + 9


def test_time_beat_roundtrip_and_extrapolation():
    times = (1.0, 2.0, 2.5, 3.5)
    assert time_to_beat(1.5, times) == pytest.approx(0.5)
    assert time_to_beat(2.25, times) == pytest.approx(1.5)
    assert time_to_beat(0.0, times) == pytest.approx(-1.0)  # before first beat
    assert time_to_beat(4.5, times) == pytest.approx(4.0)  # after last beat
    for q in (-0.5, 0.0, 1.25, 2.9, 3.7):
        assert time_to_beat(beat_to_time(q, times), times) == pytest.approx(q)


def test_tempo_uses_median_interval():
    assert tempo_bpm((0.0, 0.5, 1.0, 1.5, 3.0)) == 120
