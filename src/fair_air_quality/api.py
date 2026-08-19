import json
from datetime import datetime
from typing import Annotated, Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Query

from fair_air_quality.config import CATALOG_PATH
from fair_air_quality.database import fetch_all, initialize_catalog
from fair_air_quality.metadata import load_schema
from fair_air_quality.pipeline import processed_path

app = FastAPI(
    title="FAIR Urban Air Quality Repository",
    description="Metadata catalogue and query API for a FAIR mini air quality repository.",
    version="0.1.0",
)


def _to_utc_timestamp(value: datetime) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


@app.on_event("startup")
def startup() -> None:
    initialize_catalog()


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "name": "FAIR Urban Air Quality Repository",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "datasets": "/datasets",
        "variables": "/variables",
        "example_query": (
            "/query?dataset_id=urban-air-quality&version=1.0.0"
            "&pollutant=PM10&city=Albuquerque"
        ),
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/datasets")
def datasets() -> list[dict[str, Any]]:
    rows = fetch_all("SELECT * FROM datasets ORDER BY dataset_id")
    for row in rows:
        row["keywords"] = json.loads(row.pop("keywords_json"))
    return rows


@app.get("/datasets/{dataset_id}")
def dataset(dataset_id: str) -> dict[str, Any]:
    rows = fetch_all("SELECT * FROM datasets WHERE dataset_id = ?", (dataset_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="Dataset not found")
    row = rows[0]
    row["keywords"] = json.loads(row.pop("keywords_json"))
    return row


@app.get("/datasets/{dataset_id}/versions")
def versions(dataset_id: str) -> list[dict[str, Any]]:
    rows = fetch_all(
        "SELECT * FROM versions WHERE dataset_id = ? ORDER BY version",
        (dataset_id,),
    )
    for row in rows:
        row["provenance"] = json.loads(row.pop("provenance_json"))
    return rows


@app.get("/datasets/{dataset_id}/versions/{version}/schema")
def schema(dataset_id: str, version: str) -> dict[str, Any]:
    loaded = load_schema()
    if loaded["dataset_id"] != dataset_id or loaded["version"] != version:
        raise HTTPException(status_code=404, detail="Schema not found")
    return loaded


@app.get("/datasets/{dataset_id}/versions/{version}/files")
def files(dataset_id: str, version: str) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT role, path, format, bytes, sha256
        FROM files
        WHERE dataset_id = ? AND version = ?
        ORDER BY role
        """,
        (dataset_id, version),
    )


@app.get("/variables")
def variables(
    dataset_id: str | None = None,
    version: str | None = None,
) -> list[dict[str, Any]]:
    query = "SELECT * FROM variables"
    params: list[str] = []
    clauses: list[str] = []
    if dataset_id:
        clauses.append("dataset_id = ?")
        params.append(dataset_id)
    if version:
        clauses.append("version = ?")
        params.append(version)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY dataset_id, version, name"
    rows = fetch_all(query, tuple(params))
    for row in rows:
        row["required"] = bool(row["required"])
        row["constraints"] = json.loads(row.pop("constraints_json"))
    return rows


@app.get("/query")
def query_observations(
    dataset_id: str,
    version: str,
    pollutant: str | None = None,
    station_id: str | None = None,
    city: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> dict[str, Any]:
    path = processed_path(dataset_id, version)
    if not path.exists():
        if not CATALOG_PATH.exists():
            raise HTTPException(status_code=404, detail="Repository has not been built yet")
        raise HTTPException(status_code=404, detail="Processed data file not found")

    frame = pd.read_parquet(path)
    if pollutant:
        frame = frame[frame["pollutant"] == pollutant]
    if station_id:
        frame = frame[frame["station_id"] == station_id]
    if city:
        frame = frame[frame["city"].str.lower() == city.lower()]
    if start:
        frame = frame[frame["timestamp"] >= _to_utc_timestamp(start)]
    if end:
        frame = frame[frame["timestamp"] <= _to_utc_timestamp(end)]

    frame = frame.head(limit).copy()
    frame["timestamp"] = frame["timestamp"].astype(str)
    return {
        "dataset_id": dataset_id,
        "version": version,
        "count": len(frame),
        "records": frame.to_dict(orient="records"),
    }
