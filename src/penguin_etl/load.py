"""Load step: write the results to the output folder."""

import json
from pathlib import Path

SUMMARY_FILE = "mass_by_species_island.csv"
CLEAN_FILE = "penguins_clean.csv"
REJECTED_FILE = "rejected_rows.csv"
METRICS_FILE = "run_metrics.json"


def load(results, output_dir, metrics=None):
    """Save the summary, cleaned rows and rejected rows as CSV files.

    If `metrics` is given it is also written as JSON. Returns a dict of
    the paths that were written.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    paths = {
        "summary": output_dir / SUMMARY_FILE,
        "clean": output_dir / CLEAN_FILE,
        "rejected": output_dir / REJECTED_FILE,
    }

    results["summary"].to_csv(paths["summary"], index=False, float_format="%.2f")
    results["clean"].to_csv(paths["clean"], index=False)
    results["rejected"].to_csv(paths["rejected"], index=False)

    if metrics is not None:
        paths["metrics"] = output_dir / METRICS_FILE
        paths["metrics"].write_text(json.dumps(metrics, indent=2) + "\n")

    return paths
