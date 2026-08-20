
# ITNA — Crop Suitability Analysis for Botswana

ITNA is a data-driven agricultural planning tool that analyses historical
weather data to recommend the best crops and planting windows for locations
across Botswana.

## Features

- Dynamic Weather Fetching — Pulls 365 days of historical temperature and
  rainfall data from the Open-Meteo API for any supported location.
- Sliding-Scale Temperature Scoring — Crops are scored 0-10 based on how
  close daily temperatures are to their optimal range, with gradual falloff
  instead of hard cutoffs.
- Drought-Aware Scoring — Each crop has a drought tolerance rating (0-1).
  Dry months penalise water-sensitive crops more than drought-tolerant ones.
- Monthly Aggregation — Daily data is resampled into monthly averages for
  seasonal analysis.
- Planting Window Detection — Identifies consecutive month ranges where a
  crop scores above a configurable threshold.
- CSV Export — Automatically saves planting windows and monthly scores to
  data/outputs/.
- CLI Interface — Fully configurable from the command line.

## Supported Locations

| Location      | Coordinates         |
|---------------|---------------------|
| Serowe        | -22.38, 27.58       |
| Gaborone      | -24.65, 25.91       |
| Francistown   | -21.17, 27.51       |
| Maun          | -19.99, 23.42       |

## Installation

### Prerequisites
- Python 3.10+
- pip

### Setup

1. Clone the repository and cd into ITNA
2. Create virtual environment: python -m venv .venv
3. Activate it: source .venv/bin/activate
4. Install dependencies: pip install -r requirements.txt
5. Initialise the database: python -m src.storage.init_db

## Usage

### 1. Fetch Weather Data

Fetch Serowe data for 2025 (default):
    python -m src.ingest.weather

Fetch a specific location and year:
    python -m src.ingest.weather --location maun --year 2025

### 2. Run Crop Scoring

Basic run (defaults: serowe, 2025, threshold 7.0):
    python -m src.scoring.score_crops

Custom location and stricter threshold:
    python -m src.scoring.score_crops --location gaborone --threshold 8.5

See all available options:
    python -m src.scoring.score_crops --help

### 3. View Results

Reports are printed to the terminal and saved as CSV files in:
    data/outputs/planting_windows_<location>_<year>.csv
    data/outputs/monthly_scores_<location>_<year>.csv

## Adding New Crops

First, view existing crops to see the current schema
