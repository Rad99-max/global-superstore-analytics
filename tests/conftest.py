"""Shared fixtures. Tests never touch PostgreSQL or the real .env files."""

import psycopg
import pytest


@pytest.fixture(autouse=True)
def block_database(monkeypatch):
    """Fail any attempt to open a PostgreSQL connection during tests."""

    def refuse(*args, **kwargs):
        raise RuntimeError("Tests must not connect to PostgreSQL")

    monkeypatch.setattr(psycopg, "connect", refuse)
