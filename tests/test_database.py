"""Tests for the optional database load.

These use an in-memory SQLite database (built into Python), so they run
anywhere without a MySQL server. The real pipeline uses the same function
with a PyMySQL connection.
"""

import sqlite3

import pandas as pd
import pytest

from penguin_etl.database import get_db_config, load_to_database

SUMMARY = pd.DataFrame({
    "species": ["Adelie", "Gentoo"],
    "island": ["Dream", "Biscoe"],
    "penguin_count": [3, 3],
    "avg_body_mass_kg": [3.48, 5.30],
})

METRICS = {
    "input_file": "data/penguins_sample.csv",
    "records_read": 21,
    "duplicates_removed": 1,
    "records_rejected": 3,
    "records_written": 17,
    "elapsed_seconds": 0.02,
}


def test_database_load_writes_summary_and_run_row():
    conn = sqlite3.connect(":memory:")
    written = load_to_database(conn, SUMMARY, METRICS, placeholder="?")

    assert written == 2
    rows = conn.execute(
        "SELECT species, island, penguin_count, avg_body_mass_kg "
        "FROM mass_by_species_island ORDER BY species"
    ).fetchall()
    assert rows == [("Adelie", "Dream", 3, 3.48), ("Gentoo", "Biscoe", 3, 5.30)]

    runs = conn.execute("SELECT records_read, records_written FROM pipeline_runs").fetchall()
    assert runs == [(21, 17)]


def test_running_database_load_twice_does_not_duplicate_summary():
    conn = sqlite3.connect(":memory:")
    load_to_database(conn, SUMMARY, METRICS, placeholder="?")
    load_to_database(conn, SUMMARY, METRICS, placeholder="?")

    count = conn.execute("SELECT COUNT(*) FROM mass_by_species_island").fetchone()[0]
    runs = conn.execute("SELECT COUNT(*) FROM pipeline_runs").fetchone()[0]
    assert count == 2   # replaced, not appended
    assert runs == 2    # but every run is logged


def test_db_config_is_none_when_db_host_not_set(monkeypatch):
    monkeypatch.delenv("DB_HOST", raising=False)
    assert get_db_config() is None


def test_db_config_reads_credentials_from_environment(monkeypatch):
    monkeypatch.setenv("DB_HOST", "mysql")
    monkeypatch.setenv("DB_PORT", "3307")
    monkeypatch.setenv("DB_USER", "etl_user")
    monkeypatch.setenv("DB_PASSWORD", "secret")
    monkeypatch.setenv("DB_NAME", "penguins")

    assert get_db_config() == {
        "host": "mysql",
        "port": 3307,
        "user": "etl_user",
        "password": "secret",
        "database": "penguins",
    }


def test_db_config_errors_if_password_missing(monkeypatch):
    monkeypatch.setenv("DB_HOST", "mysql")
    monkeypatch.setenv("DB_USER", "etl_user")
    monkeypatch.setenv("DB_NAME", "penguins")
    monkeypatch.delenv("DB_PASSWORD", raising=False)

    with pytest.raises(ValueError, match="DB_PASSWORD"):
        get_db_config()
