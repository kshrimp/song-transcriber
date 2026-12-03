"""Is an instrument actually playing? Decided from per-window loudness of its stems vs the mix."""

from __future__ import annotations

from collections.abc import Sequence

ACTIVE_RATIO = 0.25  # stem RMS >= 25% of mix RMS (about -12 dB) in a window = audibly playing
MIN_ACTIVE_FRACTION = 0.05  # present if playing in >= 5% of the non-silent windows
SILENT_WINDOW = 0.05  # mix windows quieter than 5% of the loudest one are ignored


def active_fraction(stem_rms: Sequence[float], mix_rms: Sequence[float]) -> float:
    """Fraction of non-silent windows in which the stem is a real part of the mix.

    Separation always leaks a little of everything into every stem; on a solo piano recording
    the horn stems sit around 0.1% of the mix. Real parts are tens of percent when they play.
    """
    if not mix_rms:
        return 0.0
    floor = max(mix_rms) * SILENT_WINDOW
    windows = [(s, m) for s, m in zip(stem_rms, mix_rms, strict=True) if m > floor]
    if not windows:
        return 0.0
    return sum(1 for s, m in windows if s >= ACTIVE_RATIO * m) / len(windows)


def is_present(fraction: float) -> bool:
    return fraction >= MIN_ACTIVE_FRACTION
