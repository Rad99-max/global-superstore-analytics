"""The autouse fixture in conftest.py blocks every PostgreSQL connection."""

import psycopg
import pytest


def test_psycopg_connect_is_blocked():
    with pytest.raises(RuntimeError, match="must not connect"):
        psycopg.connect(host="localhost", dbname="sales_dwh")
