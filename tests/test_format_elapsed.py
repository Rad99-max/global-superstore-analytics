"""run_pipeline.format_elapsed: rounding to hundredths and carry into minutes/hours."""

import pytest

from run_pipeline import format_elapsed


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, "0.00s"),
        (0.004, "0.00s"),          # rounds down to zero
        (1.234, "1.23s"),
        (59.994, "59.99s"),        # still under a minute
    ],
)
def test_seconds_only(seconds, expected):
    assert format_elapsed(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (59.996, "1m 00.00s"),     # rounding carries into minutes
        (61.5, "1m 01.50s"),
    ],
)
def test_minutes(seconds, expected):
    assert format_elapsed(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (3599.999, "1h 00m 00.00s"),  # rounding carries into hours
        (3661.5, "1h 01m 01.50s"),
    ],
)
def test_hours(seconds, expected):
    assert format_elapsed(seconds) == expected
