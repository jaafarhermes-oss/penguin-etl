"""Optional extra load step: copy the results into a MySQL database.

This only runs when DB_HOST is set (see .env.example). The connection
details all come from environment variables so no passwords end up in
the code or in git.

The write functions take any DB-API connection (pymysql, sqlite3, ...),
which is what lets the tests check them with an in-memory SQLite database.
"""

import os

SUMMARY_TABLE = "mass_by_species_island"
RUNS_TABLE = "pipeline_runs"


def get_db_config():
    """Read the database settings from the environment.

    Returns None when DB_HOST isn't set, meaning "skip the database load".
    """
    host = os.getenv("DB_HOST")
    if not host:
        return None

    missing = [v for v in ("DB_USER", "DB_PASSWORD", "DB_NAME") if not os.getenv(v)]
    if missing:
        raise ValueError(f"DB_HOST is set but these are missing: {missing}")

    return {
        "host": host,
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "database": os.getenv("DB_NAME"),
    }


def connect_mysql(config):
    """Open a MySQL connection with PyMySQL."""
    import pymysql  # imported here so the file-only pipeline doesn't need it

    return pymysql.connect(**config, connect_timeout=10)


def create_tables(conn):
    """Create the two tables if they don't exist yet."""
    cur = conn.cursor()
    cur.execute(
        f"""CREATE TABLE IF NOT EXISTS {SUMMARY_TABLE} (
            species VARCHAR(50) NOT NULL,
            island VARCHAR(50) NOT NULL,
            penguin_count INT NOT NULL,
            avg_body_mass_kg DECIMAL(6, 2) NOT NULL,
            PRIMARY KEY (species, island)
        )"""
    )
    cur.execute(
        f"""CREATE TABLE IF NOT EXISTS {RUNS_TABLE} (
            input_file VARCHAR(255),
            records_read INT,
            duplicates_removed INT,
            records_rejected INT,
            records_written INT,
            elapsed_seconds DOUBLE
        )"""
    )
    cur.close()


def load_to_database(conn, summary, metrics, placeholder="%s"):
    """Replace the summary table contents and log this run.

    The summary table is cleared first, so running the pipeline twice
    gives the same table instead of doubled rows. Each run adds one row
    to pipeline_runs. `placeholder` is "%s" for PyMySQL and "?" for SQLite.

    Returns the number of summary rows written.
    """
    p = placeholder
    create_tables(conn)
    cur = conn.cursor()

    cur.execute(f"DELETE FROM {SUMMARY_TABLE}")
    rows = [
        (r.species, r.island, int(r.penguin_count), float(r.avg_body_mass_kg))
        for r in summary.itertuples(index=False)
    ]
    cur.executemany(
        f"INSERT INTO {SUMMARY_TABLE} (species, island, penguin_count, avg_body_mass_kg) "
        f"VALUES ({p}, {p}, {p}, {p})",
        rows,
    )

    cur.execute(
        f"INSERT INTO {RUNS_TABLE} (input_file, records_read, duplicates_removed, "
        f"records_rejected, records_written, elapsed_seconds) "
        f"VALUES ({p}, {p}, {p}, {p}, {p}, {p})",
        (
            metrics["input_file"],
            metrics["records_read"],
            metrics["duplicates_removed"],
            metrics["records_rejected"],
            metrics["records_written"],
            metrics["elapsed_seconds"],
        ),
    )

    conn.commit()
    cur.close()
    return len(rows)
