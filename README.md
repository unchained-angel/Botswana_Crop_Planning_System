# ITNA — Crop Suitability Analysis for Botswana

ITNA is a data-driven agricultural planning tool that analyses historical
weather data to recommend the best crops and planting windows for locations
across Botswana.

## Features

- Dynamic Weather Fetching from Open-Meteo API
- Sliding-Scale Temperature Scoring (0-10)
- Drought-Aware Scoring with per-crop tolerance
- Monthly Aggregation and Planting Window Detection
- CSV Export to data/outputs/
- Full CLI Interface

## Supported Locations

- Serowe (-22.38, 27.58)
- Gaborone (-24.65, 25.91)
- Francistown (-21.17, 27.51)
- Maun (-19.99, 23.42)

## Installation

1. Clone the repository and cd into ITNA
2. Create virtual environment: python -m venv .venv
3. Activate it: source .venv/bin/activate
4. Install deps: pip install -r requirements.txt
5. Init database: python -m src.storage.init_db

## Usage

Fetch weather data:
    python -m src.ingest.soil --location maun --year 2025

Run crop scoring:
    python -m src.scoring.score_crops --location maun --threshold 8.5

See all options:
    python -m src.scoring.score_crops --help

Results are saved to:
    data/outputs/planting_windows_<location>_<year>.csv
    data/outputs/monthly_scores_<location>_<year>.csv

## Adding New Crops

First, view existing crops:

    import duckdb
    con = duckdb.connect("data/crop_data.duckdb")
    print(con.sql("SELECT * FROM crop_rules"))
    con.close()

Then insert a new crop. Column order is:
crop_name, min_temp, optimal_min, optimal_max, max_temp, drought_tolerance

    import duckdb
    con = duckdb.connect("data/crop_data.duckdb")
    con.execute("""
        INSERT INTO crop_rules VALUES
        ('Sorghum', 10, 25, 35, 42, 0.85)
    """)
    print(con.sql("SELECT * FROM crop_rules"))
    con.close()

## Project Structure

    ITNA/
    ├── data/
    │   ├── crop_data.duckdb
    │   └── outputs/
    ├── src/
    │   ├── ingest/
    │   │   └── soil.py
    │   ├── scoring/
    │   │   └── score_crops.py
    │   └── storage/
    │       └── init_db.py
    ├── requirements.txt
    └── README.md

## Tech Stack

- Python, DuckDB, Pandas, Open-Meteo API, argparse
