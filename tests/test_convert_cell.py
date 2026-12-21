"""pipeline.load_raw.convert_cell: strict Excel -> PostgreSQL type adaptation."""

from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from pipeline.load_raw import LoaderError, convert_cell

SECRET = "SECRET-SOURCE-VALUE"


def cell(value, data_type="n"):
    return SimpleNamespace(value=value, data_type=data_type)


def convert(value, data_type, kind, **kwargs):
    return convert_cell(cell(value, data_type), kind, "Orders", "B2", **kwargs)


# --- cell types and empty cells -------------------------------------------

@pytest.mark.parametrize("data_type", ["f", "e"])
def test_formula_and_error_cells_rejected(data_type):
    with pytest.raises(LoaderError, match=r"^Orders!B2: formula or Excel error"):
        convert("=A1", data_type, "text")


def test_unknown_cell_type_rejected():
    with pytest.raises(LoaderError, match="unsupported Excel cell type"):
        convert(1, "x", "integer")


def test_empty_numeric_cell_is_null():
    assert convert(None, "n", "double precision") is None


@pytest.mark.parametrize("data_type", ["s", "inlineStr"])
def test_empty_text_cell_rejected(data_type):
    with pytest.raises(LoaderError, match="ambiguous empty-text"):
        convert(None, data_type, "text")


# --- text -----------------------------------------------------------------

def test_text_value_kept():
    assert convert("Furniture", "s", "text") == "Furniture"


def test_text_expected_but_number_given():
    with pytest.raises(LoaderError, match="expected text"):
        convert(42, "n", "text")


def test_text_with_nul_rejected():
    with pytest.raises(LoaderError, match="NUL character"):
        convert("ab\x00c", "s", "text")


# --- integer --------------------------------------------------------------

@pytest.mark.parametrize("value", [5, 5.0])
def test_integer_from_whole_number(value):
    result = convert(value, "n", "integer")
    assert result == 5 and type(result) is int


@pytest.mark.parametrize("value", [5.5, float("nan"), float("inf")])
def test_integer_rejects_fraction_and_non_finite(value):
    with pytest.raises(LoaderError, match="fractional or non-finite"):
        convert(value, "n", "integer")


@pytest.mark.parametrize(("value", "data_type"), [(SECRET, "s"), (True, "b")])
def test_integer_rejects_text_and_bool(value, data_type):
    with pytest.raises(LoaderError, match="expected numeric integer") as error:
        convert(value, data_type, "integer")
    assert SECRET not in str(error.value)


def test_integer_range():
    assert convert(-(2**31), "n", "integer") == -(2**31)
    assert convert(2**31 - 1, "n", "integer") == 2**31 - 1
    with pytest.raises(LoaderError, match="INTEGER overflow"):
        convert(2**31, "n", "integer")


# --- date -----------------------------------------------------------------

def test_midnight_datetime_becomes_date():
    result = convert(datetime(2015, 1, 2), "d", "date")
    assert result == date(2015, 1, 2) and type(result) is date


def test_plain_date_kept():
    assert convert(date(2015, 1, 2), "d", "date") == date(2015, 1, 2)


@pytest.mark.parametrize(
    "value",
    [datetime(2015, 1, 2, 10, 30), datetime(2015, 1, 2, tzinfo=timezone.utc)],
)
def test_date_rejects_time_or_timezone(value):
    with pytest.raises(LoaderError, match="would discard time/timezone"):
        convert(value, "d", "date")


def test_date_rejects_text():
    with pytest.raises(LoaderError, match="expected an Excel date"):
        convert("2015-01-02", "s", "date")


# --- double precision -----------------------------------------------------

@pytest.mark.parametrize(("value", "expected"), [(1, 1.0), (2.5, 2.5), (-0.4, -0.4)])
def test_double_from_number(value, expected):
    result = convert(value, "n", "double precision")
    assert result == expected and type(result) is float


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_double_rejects_non_finite(value):
    with pytest.raises(LoaderError, match="non-finite numeric measure"):
        convert(value, "n", "double precision")


@pytest.mark.parametrize(("value", "data_type"), [("1.5", "s"), (True, "b")])
def test_double_rejects_text_and_bool(value, data_type):
    with pytest.raises(LoaderError, match="expected a numeric measure"):
        convert(value, data_type, "double precision")


# --- Postal Code ----------------------------------------------------------

@pytest.mark.parametrize(("value", "data_type"), [("10024", "s"), (10024, "n")])
def test_postal_code_becomes_text(value, data_type):
    assert convert(value, data_type, "text", postal=True) == "10024"


def test_postal_code_rejects_float():
    with pytest.raises(LoaderError, match="Postal Code must be original text"):
        convert(10024.0, "n", "text", postal=True)


# --- unknown kind ---------------------------------------------------------

def test_unknown_target_type():
    with pytest.raises(LoaderError, match="unknown target type"):
        convert(1, "n", "money")
