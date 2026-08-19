# FAIR Mini Data Repository for Urban Air Quality Data

This project implements a small FAIR-oriented data repository for urban air quality observations. It keeps the original dataset as CSV, creates a cleaned Parquet version, stores metadata in JSON/YAML and SQLite, and exposes catalogue and query endpoints through FastAPI.

## Technology Stack

- Python for backend and data pipeline
- Pandas for loading, cleaning, and validating CSV data
- CSV for raw data
- Parquet for processed data
- JSON and YAML for dataset metadata and schema
- SQLite for the metadata catalogue
- FastAPI and Uvicorn for the API
- Python `hashlib` for SHA256 checksums

## Repository Layout

```text
data/
  raw/                         Original CSV dataset
  metadata/                    JSON/YAML metadata records
  processed/                   Generated Parquet files
  catalog.sqlite               Generated SQLite metadata catalogue
src/fair_air_quality/
  api.py                       FastAPI application
  checksums.py                 SHA256 helpers
  cli.py                       Pipeline and API commands
  config.py                    Project paths
  database.py                  SQLite catalogue schema and writes
  metadata.py                  JSON/YAML loading
  openaq.py                    OpenAQ public archive downloader
  pipeline.py                  CSV cleaning, validation, Parquet export
tests/
  test_pipeline.py             Focused unit tests for processing
```

## Quick Start

Create a virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
```

Run the pipeline:

```powershell
python -m fair_air_quality.cli build
```

The included raw CSV is a real OpenAQ archive extract for location `2178` on `2022-05-03`.
To download another public OpenAQ archive day:

```powershell
python -m fair_air_quality.cli fetch-openaq --location-id 2178 --year 2022 --month 5 --day 3
```

Start the API:

```powershell
python -m fair_air_quality.cli serve
```

The API will be available at `http://127.0.0.1:8000`.
Open `http://127.0.0.1:8000` for a small API landing response, or `http://127.0.0.1:8000/docs` for the interactive FastAPI documentation.

## Main API Endpoints

- `GET /`
- `GET /health`
- `GET /datasets`
- `GET /datasets/{dataset_id}`
- `GET /datasets/{dataset_id}/versions`
- `GET /datasets/{dataset_id}/versions/{version}/schema`
- `GET /datasets/{dataset_id}/versions/{version}/files`
- `GET /variables`
- `GET /query`

Example query:

```text
http://127.0.0.1:8000/query?dataset_id=urban-air-quality&version=1.0.0&pollutant=PM10&city=Albuquerque
```


## Critical Design Decisions

See [docs/design_decisions.md](docs/design_decisions.md).

## Running Tests

```powershell
pytest
```
