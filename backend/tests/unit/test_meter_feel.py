from app.core.feel import detect_feel
from app.core.meter import infer_beats_per_bar
from app.core.types import Feel


def _beats(n: int) -> tuple[float, ...]:
    return tuple(0.5 * i for i in range(n))


def test_meter_is_mode_of_beats_between_downbeats():
    beats = _beats(30)
    assert infer_beats_per_bar(beats, beats[::3]) == 3
    assert infer_beats_per_bar(beats, beats[::4]) == 4


def test_two_beat_bars_are_read_as_four_four():
    beats = _beats(30)
    assert infer_beats_per_bar(beats, beats[::2]) == 4


def test_meter_falls_back_to_four():
    beats = _beats(30)
    assert infer_beats_per_bar(beats, beats[::5]) == 4
    assert infer_beats_per_bar(beats, ()) == 4


def test_swung_offbeats_detect_swing():
    onsets = [b + d for b in range(30) for d in (0.0, 0.66)]
    assert detect_feel(onsets) is Feel.SWING


def test_straight_offbeats_detect_straight():
    onsets = [b + d for b in range(30) for d in (0.0, 0.5)]
    assert detect_feel(onsets) is Feel.STRAIGHT


def test_too_few_offbeats_is_straight():
    assert detect_feel([b + 0.66 for b in range(5)]) is Feel.STRAIGHT
