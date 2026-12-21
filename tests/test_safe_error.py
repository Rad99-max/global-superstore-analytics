"""pipeline.load_raw.safe_error: only loader-authored text, never driver/source values."""

import psycopg
import psycopg.errors
import pytest

from pipeline.config import ConfigError
from pipeline.load_raw import LoaderError, safe_error

SECRET = "SECRET-SOURCE-VALUE"


@pytest.mark.parametrize("error_type", [LoaderError, ConfigError])
def test_own_errors_keep_message(error_type):
    text = safe_error("Preflight", error_type("Required SQL file missing"))
    assert text == (
        f"stage=Preflight; type={error_type.__name__}; Required SQL file missing"
    )


def test_psycopg_error_shows_only_sqlstate():
    text = safe_error("T3 COPY", psycopg.errors.UniqueViolation(SECRET))
    assert text == (
        "stage=T3 COPY; type=UniqueViolation; "
        "PostgreSQL operation failed; SQLSTATE=23505"
    )
    assert SECRET not in text


def test_psycopg_error_without_sqlstate():
    text = safe_error("connect", psycopg.OperationalError(SECRET))
    assert text.endswith("SQLSTATE=unknown")
    assert SECRET not in text


def test_os_error_shows_only_errno():
    error = FileNotFoundError(2, "No such file", f"C:/data/{SECRET}.xlsx")
    text = safe_error("source snapshot", error)
    assert text == (
        "stage=source snapshot; type=FileNotFoundError; "
        "File/connection operation failed; errno=2"
    )
    assert SECRET not in text


@pytest.mark.parametrize("error", [ValueError(SECRET), KeyError(SECRET), RuntimeError(SECRET)])
def test_other_errors_are_suppressed(error):
    text = safe_error("Excel preparation", error)
    assert text.endswith("Operation failed; original message suppressed")
    assert f"type={type(error).__name__}" in text
    assert SECRET not in text
