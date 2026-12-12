"""Extract step: read the raw penguins CSV."""

from pathlib import Path

import pandas as pd

EXPECTED_COLUMNS = [
    "species",
    "island",
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "sex",
    "year",
]


def extract(csv_path):
    """Read the raw CSV and return it as a DataFrame.

    Everything is read as text on purpose. Type conversion happens in the
    transform step, so a bad value like "abc" in body_mass_g doesn't crash
    the read -- we want to catch it and report it instead.
    """
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Input file not found: {csv_path}")

    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)

    # Column names in some copies of the dataset have stray spaces/capitals
    df.columns = [c.strip().lower() for c in df.columns]

    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Input is missing required columns: {missing}")

    return df[EXPECTED_COLUMNS]
