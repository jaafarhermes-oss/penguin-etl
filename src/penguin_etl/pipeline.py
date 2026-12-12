"""Entry point that runs extract -> transform -> load.

Usage:
    python -m penguin_etl.pipeline --input data/penguins_sample.csv --output output
"""

import argparse
import os
import time

from penguin_etl.database import connect_mysql, get_db_config, load_to_database
from penguin_etl.extract import extract
from penguin_etl.load import load
from penguin_etl.transform import transform

DEFAULT_INPUT = os.getenv("INPUT_FILE", "data/penguins_sample.csv")
DEFAULT_OUTPUT = os.getenv("OUTPUT_DIR", "output")


def run_pipeline(input_path, output_dir):
    """Run all three stages and return the run metrics."""
    start = time.perf_counter()

    raw = extract(input_path)
    results = transform(raw)

    metrics = {
        "input_file": str(input_path),
        "records_read": len(raw),
        "duplicates_removed": results["duplicates_removed"],
        "records_rejected": len(results["rejected"]),
        "records_written": len(results["clean"]),
        "summary_rows": len(results["summary"]),
    }
    # time is measured before writing the metrics file so it can go in it
    metrics["elapsed_seconds"] = round(time.perf_counter() - start, 3)

    # Optional: also load into MySQL if DB_HOST etc. are set
    db_config = get_db_config()
    if db_config is None:
        metrics["database_rows_written"] = None
    else:
        conn = connect_mysql(db_config)
        try:
            metrics["database_rows_written"] = load_to_database(
                conn, results["summary"], metrics
            )
        finally:
            conn.close()

    load(results, output_dir, metrics)
    return metrics


def main():
    parser = argparse.ArgumentParser(description="Palmer Penguins ETL pipeline")
    parser.add_argument("--input", default=DEFAULT_INPUT, help="path to the raw CSV")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="folder for the results")
    args = parser.parse_args()

    metrics = run_pipeline(args.input, args.output)

    print("Pipeline finished")
    print(f"  records read:       {metrics['records_read']}")
    print(f"  duplicates removed: {metrics['duplicates_removed']}")
    print(f"  records rejected:   {metrics['records_rejected']}")
    print(f"  records written:    {metrics['records_written']}")
    print(f"  elapsed:            {metrics['elapsed_seconds']}s")
    if metrics["database_rows_written"] is None:
        print("  database:           skipped (DB_HOST not set)")
    else:
        print(f"  database:           {metrics['database_rows_written']} rows written to MySQL")
    print(f"  output folder:      {args.output}")


if __name__ == "__main__":
    main()
