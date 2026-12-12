"""Tests for the penguin ETL pipeline.

Each test uses a small, fixed input so the expected answer can be worked
out by hand. Run with:  pytest -v
"""

from pathlib import Path

import pandas as pd
import pytest

from penguin_etl.extract import EXPECTED_COLUMNS, extract
from penguin_etl.load import load
from penguin_etl.pipeline import run_pipeline
from penguin_etl.transform import transform

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = REPO_ROOT / "data" / "penguins_sample.csv"
EXPECTED_SUMMARY = REPO_ROOT / "expected" / "mass_by_species_island.csv"

HEADER = "species,island,bill_length_mm,bill_depth_mm,flipper_length_mm,body_mass_g,sex,year\n"


def write_csv(tmp_path, rows):
    """Helper: write a tiny CSV with the standard header and return its path."""
    path = tmp_path / "input.csv"
    path.write_text(HEADER + "".join(r + "\n" for r in rows))
    return path


# 1. Extraction
def test_extract_reads_all_21_sample_rows_with_expected_columns():
    df = extract(SAMPLE_CSV)

    assert len(df) == 21
    assert list(df.columns) == EXPECTED_COLUMNS
    # first row of the sample, read as text
    assert df.loc[0, "species"] == "Adelie"
    assert df.loc[0, "island"] == "Torgersen"
    assert df.loc[0, "body_mass_g"] == "3750"


def test_extract_missing_column_raises_clear_error(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("species,island\nAdelie,Dream\n")

    with pytest.raises(ValueError, match="missing required columns"):
        extract(path)


# 2. Transformation
def test_transform_converts_grams_to_kg_and_averages_by_group(tmp_path):
    # two Gentoo on Biscoe: 4500 g and 5700 g -> average 5.10 kg
    # one Adelie on Dream: 3250 g -> 3.25 kg
    path = write_csv(tmp_path, [
        "Gentoo,Biscoe,46.1,13.2,211,4500,female,2007",
        "Gentoo,Biscoe,50,16.3,230,5700,male,2007",
        "Adelie,Dream,39.5,16.7,178,3250,female,2007",
    ])
    results = transform(extract(path))

    clean = results["clean"]
    assert clean["body_mass_kg"].tolist() == [4.5, 5.7, 3.25]

    summary = results["summary"].set_index(["species", "island"])
    assert summary.loc[("Gentoo", "Biscoe"), "avg_body_mass_kg"] == 5.10
    assert summary.loc[("Gentoo", "Biscoe"), "penguin_count"] == 2
    assert summary.loc[("Adelie", "Dream"), "avg_body_mass_kg"] == 3.25


def test_transform_removes_exact_duplicate_rows(tmp_path):
    path = write_csv(tmp_path, [
        "Adelie,Torgersen,39.3,20.6,190,3650,male,2007",
        "Adelie,Torgersen,39.3,20.6,190,3650,male,2007",
    ])
    results = transform(extract(path))

    assert results["duplicates_removed"] == 1
    assert len(results["clean"]) == 1


# 3. Invalid or missing data
def test_rows_with_missing_or_bad_body_mass_are_rejected(tmp_path):
    path = write_csv(tmp_path, [
        "Adelie,Torgersen,39.1,18.7,181,3750,male,2007",      # good
        "Adelie,Torgersen,NA,NA,NA,NA,NA,2007",               # mass missing
        "Gentoo,Biscoe,47.6,14.5,215,abc,male,2007",          # mass not a number
        "Chinstrap,Dream,45.4,18.7,188,-3525,female,2007",    # mass negative
    ])
    results = transform(extract(path))

    assert len(results["clean"]) == 1
    assert len(results["rejected"]) == 3
    assert results["rejected"]["reason"].tolist() == [
        "body_mass_g missing or not a number",
        "body_mass_g missing or not a number",
        "body_mass_g must be positive",
    ]


def test_missing_sex_is_kept_and_filled_with_unknown(tmp_path):
    path = write_csv(tmp_path, ["Adelie,Torgersen,34.1,18.1,193,3475,NA,2007"])
    results = transform(extract(path))

    assert len(results["clean"]) == 1
    assert results["clean"].loc[0, "sex"] == "unknown"


# 4. Loading
def test_load_writes_summary_with_expected_columns_and_values(tmp_path):
    summary = pd.DataFrame({
        "species": ["Adelie"],
        "island": ["Dream"],
        "penguin_count": [3],
        "avg_body_mass_kg": [3.48],
    })
    results = {
        "summary": summary,
        "clean": pd.DataFrame({"species": ["Adelie"]}),
        "rejected": pd.DataFrame({"species": [], "reason": []}),
    }
    paths = load(results, tmp_path / "out", metrics={"records_read": 3})

    saved = pd.read_csv(paths["summary"])
    assert list(saved.columns) == ["species", "island", "penguin_count", "avg_body_mass_kg"]
    assert saved.loc[0, "species"] == "Adelie"
    assert saved.loc[0, "penguin_count"] == 3
    assert saved.loc[0, "avg_body_mass_kg"] == 3.48
    assert paths["metrics"].exists()


# 5. Complete pipeline
def test_full_pipeline_on_sample_matches_expected_output(tmp_path, monkeypatch):
    monkeypatch.delenv("DB_HOST", raising=False)  # file output only for this test
    out_dir = tmp_path / "output"
    metrics = run_pipeline(SAMPLE_CSV, out_dir)

    # 21 rows in, 1 duplicate dropped, 3 rejected -> 17 kept
    assert metrics["records_read"] == 21
    assert metrics["duplicates_removed"] == 1
    assert metrics["records_rejected"] == 3
    assert metrics["records_written"] == 17

    actual = (out_dir / "mass_by_species_island.csv").read_text()
    expected = EXPECTED_SUMMARY.read_text()
    assert actual == expected
