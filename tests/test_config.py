"""pipeline.config.load_settings: file-based settings, no process env overrides."""

import re
from pathlib import Path

import pytest

from pipeline.config import SOURCE_FILE, ConfigError, load_settings

PASSWORD = "test-password-not-real"
REQUIRED = (
    "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB",
    "POSTGRES_USER", "POSTGRES_PASSWORD",
)
BASE = {"POSTGRES_USER": "tester", "POSTGRES_PASSWORD": PASSWORD}
PROFILE = {"POSTGRES_PORT": "5432", "POSTGRES_DB": "sales_dwh"}
DEV = {"POSTGRES_HOST": "dev.example", **PROFILE}
PROD = {"POSTGRES_HOST": "prod.example", **PROFILE}


def write_env(path: Path, values: dict, encoding: str = "utf-8") -> None:
    """None writes a bare KEY line (python-dotenv reads it as a key without value)."""
    lines = [key if value is None else f"{key}={value}" for key, value in values.items()]
    path.write_text("\n".join(lines) + "\n", encoding=encoding)


@pytest.fixture
def make_root(tmp_path):
    """Write the four env files into tmp_path; defaults select the prod profile."""

    def make(*, base=BASE, local=None, dev=DEV, prod=PROD, skip=()):
        files = {
            ".env": base,
            ".env.local": {"USE_PROD_ENV": "1"} if local is None else local,
            ".env.dev": dev,
            ".env.prod": prod,
        }
        for name, values in files.items():
            if name not in skip:
                write_env(tmp_path / name, values)
        return tmp_path

    return make


# --- profile switch -------------------------------------------------------

@pytest.mark.parametrize(("switch", "host"), [("1", "prod.example"), ("0", "dev.example")])
def test_switch_selects_profile(make_root, switch, host):
    settings = load_settings(make_root(local={"USE_PROD_ENV": switch}))
    assert settings.host == host
    assert settings.port == 5432
    assert settings.database == "sales_dwh"
    assert settings.user == "tester"


@pytest.mark.parametrize(
    "local",
    [{}, {"USE_PROD_ENV": ""}, {"USE_PROD_ENV": "2"}, {"USE_PROD_ENV": "true"}],
)
def test_switch_must_be_explicit(make_root, local):
    with pytest.raises(ConfigError, match="USE_PROD_ENV must be explicitly 0 or 1"):
        load_settings(make_root(local=local))


# --- files ----------------------------------------------------------------

@pytest.mark.parametrize("missing", [".env", ".env.local", ".env.prod"])
def test_missing_file(make_root, missing):
    with pytest.raises(ConfigError, match=rf"file missing: {re.escape(missing)}$"):
        load_settings(make_root(skip=(missing,)))


def test_unused_profile_is_not_required(make_root):
    # USE_PROD_ENV=1: .env.dev is never read
    assert load_settings(make_root(skip=(".env.dev",))).host == "prod.example"


def test_reads_file_with_bom(make_root):
    root = make_root()
    write_env(root / ".env", BASE, encoding="utf-8-sig")
    assert load_settings(root).user == "tester"


# --- merge rules ----------------------------------------------------------

def test_profile_overrides_base(make_root):
    root = make_root(base={**BASE, "POSTGRES_HOST": "base.example"})
    assert load_settings(root).host == "prod.example"


def test_profile_key_without_value_keeps_base(make_root):
    root = make_root(
        base={**BASE, "POSTGRES_HOST": "base.example"},
        prod={**PROD, "POSTGRES_HOST": None},
    )
    assert load_settings(root).host == "base.example"


def test_process_environment_does_not_override(make_root, monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "from-process")
    monkeypatch.setenv("USE_PROD_ENV", "0")
    assert load_settings(make_root()).host == "prod.example"


def test_no_variable_expansion(make_root, monkeypatch):
    monkeypatch.setenv("SOME_USER", "expanded")
    root = make_root(base={**BASE, "POSTGRES_USER": "${SOME_USER}"})
    assert load_settings(root).user == "${SOME_USER}"


# --- validation -----------------------------------------------------------

@pytest.mark.parametrize("name", REQUIRED)
def test_required_setting_missing(make_root, name):
    base = {k: v for k, v in BASE.items() if k != name}
    prod = {k: v for k, v in PROD.items() if k != name}
    with pytest.raises(ConfigError, match=rf"Required setting missing: {name}$"):
        load_settings(make_root(base=base, prod=prod))


def test_empty_value_counts_as_missing(make_root):
    root = make_root(base={**BASE, "POSTGRES_PASSWORD": ""})
    with pytest.raises(ConfigError, match="Required setting missing: POSTGRES_PASSWORD$"):
        load_settings(root)


def test_database_must_be_sales_dwh(make_root):
    root = make_root(prod={**PROD, "POSTGRES_DB": "other_db"})
    with pytest.raises(ConfigError, match="POSTGRES_DB must be sales_dwh"):
        load_settings(root)


@pytest.mark.parametrize(
    ("port", "message"),
    [("abc", "must be an integer"), ("0", "outside the valid range"),
     ("65536", "outside the valid range")],
)
def test_invalid_port(make_root, port, message):
    root = make_root(prod={**PROD, "POSTGRES_PORT": port})
    with pytest.raises(ConfigError, match=message) as error:
        load_settings(root)
    # error messages never include setting values
    assert port not in str(error.value)
    assert PASSWORD not in str(error.value)


@pytest.mark.parametrize("port", ["1", "65535"])
def test_port_range_edges_are_valid(make_root, port):
    root = make_root(prod={**PROD, "POSTGRES_PORT": port})
    assert load_settings(root).port == int(port)


# --- Settings object ------------------------------------------------------

def test_settings_hide_password_and_build_paths(make_root):
    root = make_root()
    settings = load_settings(root)
    assert PASSWORD not in repr(settings)
    assert settings.root == root.resolve()
    assert settings.source_path == root.resolve() / SOURCE_FILE
    kwargs = settings.connection_kwargs()
    assert kwargs["host"] == "prod.example"
    assert kwargs["port"] == 5432
    assert kwargs["dbname"] == "sales_dwh"
    assert kwargs["user"] == "tester"
    assert kwargs["password"] == PASSWORD
