"""Transform step: clean the raw rows and build the summary table."""

import pandas as pd

NUMERIC_COLUMNS = [
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "year",
]

# Things the raw file uses to mean "no value"
MISSING_MARKERS = ["", "NA", "N/A", "na", "NaN", "nan"]


def clean_types(df):
    """Trim text, turn missing markers into real NaN, and convert numbers.

    Anything that can't be parsed as a number (e.g. "abc") becomes NaN,
    which the validation step then catches.
    """
    df = df.copy()
    for col in df.columns:
        df[col] = df[col].str.strip()
    df = df.replace(MISSING_MARKERS, pd.NA)

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["species"] = df["species"].str.title()
    df["island"] = df["island"].str.title()
    df["sex"] = df["sex"].str.lower().fillna("unknown")
    return df


def remove_duplicates(df):
    """Drop rows that are exact copies of an earlier row.

    Returns (deduplicated_df, number_of_rows_removed).
    """
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    return df, before - len(df)


def split_valid_invalid(df):
    """Separate rows we can use from rows we have to reject.

    A row is rejected if it has no species or island, or if body_mass_g is
    missing, not a number, or not positive. Rejected rows keep a `reason`
    column so it's easy to see why they were dropped.
    """
    reasons = pd.Series(pd.NA, index=df.index, dtype="object")

    reasons[df["body_mass_g"] <= 0] = "body_mass_g must be positive"
    reasons[df["body_mass_g"].isna()] = "body_mass_g missing or not a number"
    reasons[df["island"].isna()] = "island missing"
    reasons[df["species"].isna()] = "species missing"

    bad = reasons.notna()
    valid = df[~bad].reset_index(drop=True)
    rejected = df[bad].assign(reason=reasons[bad]).reset_index(drop=True)
    return valid, rejected


def add_body_mass_kg(df):
    """Add body_mass_kg (grams / 1000)."""
    df = df.copy()
    df["body_mass_kg"] = df["body_mass_g"] / 1000
    return df


def summarize(df):
    """Average body mass (kg) and penguin count for each species + island."""
    summary = (
        df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
        )
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    summary["avg_body_mass_kg"] = summary["avg_body_mass_kg"].round(2)
    return summary


def transform(raw_df):
    """Run every transformation in order.

    Returns a dict with the cleaned rows, the summary, the rejected rows
    and a couple of counts for the run report.
    """
    df = clean_types(raw_df)
    df, duplicates_removed = remove_duplicates(df)
    valid, rejected = split_valid_invalid(df)
    valid = add_body_mass_kg(valid)

    return {
        "clean": valid,
        "summary": summarize(valid),
        "rejected": rejected,
        "duplicates_removed": duplicates_removed,
    }
