from app.core.presence import active_fraction, is_present


def test_bleed_is_not_presence():
    mix = [1.0] * 100
    assert active_fraction([0.001] * 100, mix) == 0.0
    assert not is_present(active_fraction([0.001] * 100, mix))


def test_part_playing_for_a_fifth_of_the_tune_is_present():
    mix = [1.0] * 100
    stem = [0.5] * 20 + [0.001] * 80
    assert active_fraction(stem, mix) == 0.2
    assert is_present(0.2)


def test_silent_windows_are_ignored():
    mix = [1.0] * 10 + [0.0] * 90  # 90 s of silence must not dilute the 10 s of music
    stem = [0.5] * 10 + [0.0] * 90
    assert active_fraction(stem, mix) == 1.0


def test_empty_input():
    assert active_fraction([], []) == 0.0
