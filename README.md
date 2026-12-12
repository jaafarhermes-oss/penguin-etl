# Penguin ETL Pipeline

A small containerized ETL pipeline for Data Project 1. It reads penguin measurements from the Palmer Penguins dataset, cleans them, and works out the average body mass (in kg) for each species on each island. Everything runs inside Docker, so you don't need Python or pandas installed on your own machine.

I picked this dataset because it's small enough to check by hand but still has real problems in it, like rows with `NA` for every measurement and missing values for sex. That made it a good fit for practicing cleaning and validation.

## Architecture

![Architecture diagram](assets/architecture.svg)

The `data/` and `output/` folders on the host are mounted into the container. The pipeline reads from `/app/data` and writes to `/app/output`, so the results are still on your machine after the container exits.

## What the pipeline does

**Extract** (`src/penguin_etl/extract.py`)
- Reads the CSV with every column as text, so a bad value can't crash the read
- Lowercases and trims the column names
- Raises a clear error if a required column is missing

**Transform** (`src/penguin_etl/transform.py`)
1. **Fix data types.** Blank cells and `NA` become real missing values, and the measurement columns are converted to numbers. Anything that isn't a number (like `abc`) becomes missing.
2. **Remove duplicates.** Rows that exactly repeat an earlier row are dropped.
3. **Reject invalid rows.** A row is rejected if `body_mass_g` is missing, isn't a number, or is zero or negative, or if species or island is missing. Rejected rows are saved with a `reason` column instead of disappearing silently.
4. **Handle missing sex.** Missing `sex` is filled with `unknown`. These rows are kept because body mass is still valid.
5. **New field.** Adds `body_mass_kg` = `body_mass_g / 1000`.
6. **Summary.** Groups by species and island and calculates `penguin_count` and `avg_body_mass_kg` (rounded to 2 decimals).

**Load** (`src/penguin_etl/load.py`)
Writes four files to the output folder:

| File | What's in it |
|---|---|
| `mass_by_species_island.csv` | The main result: count and average mass per species + island |
| `penguins_clean.csv` | Every row that passed cleaning, with `body_mass_kg` added |
| `rejected_rows.csv` | Rows that were dropped and why |
| `run_metrics.json` | Records read / duplicates removed / rejected / written, and run time |

`src/penguin_etl/pipeline.py` connects the three stages and prints a short report at the end.

## Data source

- **Dataset:** Palmer Penguins (Horst, Hill & Gorman, 2020)
- **Format:** CSV
- **Sample used here:** `data/penguins_sample.csv` has 21 rows taken from the dataset. I added three broken rows on purpose so the cleaning steps have something to catch: a duplicate of an Adelie row, a Gentoo row with `abc` as the body mass, and a Chinstrap row with a negative body mass. The all-`NA` row and the row with missing sex come from the original data.

The pipeline also works on the full dataset. Download `penguins.csv` into `data/` and pass `--input data/penguins.csv` (see below).

## How to run it

You only need [Docker](https://docs.docker.com/get-docker/). Run all commands from the root of the repo.

### 1. Build the image

```bash
docker build -t penguin-etl .
```

### 2. Run the pipeline on the sample data

macOS / Linux:

```bash
docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" penguin-etl
```

Windows PowerShell:

```powershell
docker run --rm -v "${PWD}/data:/app/data" -v "${PWD}/output:/app/output" penguin-etl
```

You should see something like:

```
Pipeline finished
  records read:       21
  duplicates removed: 1
  records rejected:   3
  records written:    17
  elapsed:            0.02s
  database:           skipped (DB_HOST not set)
  output folder:      output
```

The results end up in the `output/` folder of this repo on your machine.

### 3. Run the tests

```bash
docker run --rm penguin-etl pytest -v
```

pytest prints PASSED/FAILED for each test and exits with a non-zero status if any of them fail.

### Running on a different file (optional)

```bash
docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" \
  penguin-etl python -m penguin_etl.pipeline --input data/penguins.csv --output output
```

## Configuration

The basic run above doesn't need any accounts, API keys or a `.env` file.

| Variable | Default | Used for |
|---|---|---|
| `INPUT_FILE` | `data/penguins_sample.csv` | input CSV (same as `--input`) |
| `OUTPUT_DIR` | `output` | output folder (same as `--output`) |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | not set | optional MySQL load. If `DB_HOST` is empty, the database step is skipped |
| `MYSQL_ROOT_PASSWORD` | not set | only used by the MySQL container in `docker-compose.yml` |

`.env.example` lists all of these. Copy it to `.env` to fill them in. `.env` is in `.gitignore`, so real passwords are never committed.

## Extra credit

### 1. Run metrics

Every run prints the number of records read, duplicates removed, records rejected and records written, plus the elapsed time. The same numbers are saved to `output/run_metrics.json`:

```json
{
  "input_file": "data/penguins_sample.csv",
  "records_read": 21,
  "duplicates_removed": 1,
  "records_rejected": 3,
  "records_written": 17,
  "summary_rows": 5,
  "elapsed_seconds": 0.015,
  "database_rows_written": null
}
```

### 2. Loading into MySQL

In addition to the CSV files, the pipeline can write the summary to a MySQL database (`src/penguin_etl/database.py`). The connection details come only from environment variables. It creates two tables:

- `mass_by_species_island`: the summary. It's cleared and rewritten on each run, so running twice doesn't duplicate rows.
- `pipeline_runs`: one row of metrics per run, which makes a simple run history.

`docker-compose.yml` starts a MySQL 8.4 container next to the pipeline:

```bash
cp .env.example .env          # then change the passwords in .env
docker compose up --build --abort-on-container-exit --exit-code-from etl
```

The pipeline waits for MySQL to be healthy, runs, and prints `database: 5 rows written to MySQL`. The CSV files still go to `output/` as usual. To check the table (use the password from your `.env`):

```bash
docker compose up -d mysql
docker compose exec mysql mysql -u etl_user -p penguins -e "SELECT * FROM mass_by_species_island; SELECT * FROM pipeline_runs;"
```

The data is kept in the `mysql_data` volume after the containers stop. Run `docker compose down -v` to remove everything.

### 3. Published image on GitHub Container Registry

`.github/workflows/publish.yml` builds the image, runs the tests inside it, and pushes it to GHCR whenever a version tag is pushed:

```bash
git tag v1.0.0
git push origin v1.0.0
```

Once it's published, anyone can run the pipeline without cloning or building anything:

```bash
mkdir -p output
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/jaafarhermes-oss/penguin-etl:v1.0.0
```

The sample data is already inside the image, so only the output folder has to be mounted. The tests also run from the published image:

```bash
docker run --rm ghcr.io/jaafarhermes-oss/penguin-etl:v1.0.0 pytest -v
```

<details>
<summary>Pushing by hand instead of with the workflow</summary>

```bash
echo YOUR_TOKEN | docker login ghcr.io -u jaafarhermes-oss --password-stdin
docker build -t ghcr.io/jaafarhermes-oss/penguin-etl:v1.0.0 .
docker push ghcr.io/jaafarhermes-oss/penguin-etl:v1.0.0
```

The token needs the `write:packages` scope.
</details>

## Expected output

`expected/mass_by_species_island.csv` is the result for the sample data. The full-pipeline test checks the real output against this file.

| species | island | penguin_count | avg_body_mass_kg |
|---|---|---|---|
| Adelie | Biscoe | 2 | 3.50 |
| Adelie | Dream | 3 | 3.48 |
| Adelie | Torgersen | 6 | 3.56 |
| Chinstrap | Dream | 3 | 3.68 |
| Gentoo | Biscoe | 3 | 5.30 |

Quick sanity check for one group: the Adelie penguins on Torgersen are 3750 + 3800 + 3250 + 3450 + 3650 + 3475 = 21375 g. Divided by 6, that's 3562.5 g, which rounds to 3.56 kg. The duplicate 3650 row and the all-`NA` row aren't counted.

## Tests

All tests are in `tests/test_pipeline.py` and use small, fixed inputs.

| Required case | Test | Checks |
|---|---|---|
| Extraction | `test_extract_reads_all_21_sample_rows_with_expected_columns` | 21 rows, correct columns, first row values |
| Extraction | `test_extract_missing_column_raises_clear_error` | a CSV without the needed columns raises `ValueError` |
| Transformation | `test_transform_converts_grams_to_kg_and_averages_by_group` | 4500 g and 5700 g become 4.5 and 5.7 kg and average to 5.10 |
| Transformation | `test_transform_removes_exact_duplicate_rows` | two identical rows become one |
| Invalid / missing data | `test_rows_with_missing_or_bad_body_mass_are_rejected` | `NA`, `abc` and `-3525` are rejected with the right reasons |
| Invalid / missing data | `test_missing_sex_is_kept_and_filled_with_unknown` | missing sex becomes `unknown` and the row is kept |
| Loading | `test_load_writes_summary_with_expected_columns_and_values` | the saved CSV has the right columns and values |
| Complete pipeline | `test_full_pipeline_on_sample_matches_expected_output` | 21 rows in, 17 written, and the output matches `expected/` exactly |

`tests/test_database.py` has 5 more tests for the MySQL step. They use an in-memory SQLite database that's built into Python, so they don't need a MySQL server. They check that the summary rows and run row are written, that a second run replaces the summary instead of duplicating it, and that credentials are read from (and required in) the environment.

## Project structure

```
.
├── Dockerfile
├── docker-compose.yml       # pipeline + MySQL (extra credit)
├── .env.example
├── requirements.txt
├── pytest.ini
├── .github/workflows/
│   └── publish.yml          # builds, tests and pushes to GHCR
├── data/
│   └── penguins_sample.csv
├── expected/
│   └── mass_by_species_island.csv
├── output/                  # created/filled when the pipeline runs
├── src/penguin_etl/
│   ├── extract.py
│   ├── transform.py
│   ├── load.py
│   ├── database.py          # optional MySQL load
│   └── pipeline.py
├── tests/
│   ├── test_pipeline.py
│   └── test_database.py
└── assets/
    ├── architecture.svg
    └── architecture.png
```

## Credits

- **Data:** Horst AM, Hill AP, Gorman KB (2020). *palmerpenguins: Palmer Archipelago (Antarctica) penguin data.* R package. https://allisonhorst.github.io/palmerpenguins/. Data were collected and made available by Dr. Kristen Gorman and the Palmer Station Long Term Ecological Research (LTER) Program, and are released under CC0.
- **Libraries:** [pandas](https://pandas.pydata.org/), [pytest](https://pytest.org/), [PyMySQL](https://github.com/PyMySQL/PyMySQL) and [cryptography](https://cryptography.io/), which PyMySQL uses to log in to MySQL 8.
- **Code:** written for Data Project 1 (Fall 2026). It is released under the MIT License (see `LICENSE`).
