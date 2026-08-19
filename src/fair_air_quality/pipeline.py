from pathlib import Path
from typing import Any

import pandas as pd

from fair_air_quality.checksums import sha256_file
from fair_air_quality.config import PROCESSED_DIR, PROJECT_ROOT, ensure_data_directories
from fair_air_quality.database import upsert_catalog
from fair_air_quality.metadata import load_dataset_metadata, load_schema, schema_columns


class ValidationError(ValueError):
    """Raised when a raw dataset does not match the declared schema."""


OPENAQ_RAW_COLUMNS = {
    "location_id",
    "sensors_id",
    "location",
    "datetime",
    "lat",
    "lon",
    "parameter",
    "units",
    "value",
}


def _normalize_openaq_frame(frame: pd.DataFrame, dataset: dict[str, Any]) -> pd.DataFrame:
    if not OPENAQ_RAW_COLUMNS.issubset(frame.columns):
        return frame

    provenance = dataset.get("provenance", {})
    return pd.DataFrame(
        {
            "station_id": "openaq-" + frame["location_id"].astype(str),
            "station_name": frame["location"],
            "city": provenance.get("city", "unknown"),
            "country": provenance.get("country", "unknown"),
            "latitude": frame["lat"],
            "longitude": frame["lon"],
            "timestamp": frame["datetime"],
            "pollutant": frame["parameter"].astype(str).str.upper().str.replace("PM25", "PM2.5"),
            "value": frame["value"],
            "unit": frame["units"].astype(str).str.replace("\u00b5g/m\u00b3", "ug/m3", regex=False),
            "quality_flag": "valid",
            "source": "OpenAQ",
            "source_url": provenance.get("download_url", provenance.get("source_url", "")),
        }
    )


def _coerce_column_types(frame: pd.DataFrame, schema: dict[str, Any]) -> pd.DataFrame:
    clean = frame.copy()
    for name, spec in schema["columns"].items():
        declared_type = spec["type"]
        if declared_type == "datetime":
            clean[name] = pd.to_datetime(clean[name], utc=True, errors="coerce")
        elif declared_type == "float":
            clean[name] = pd.to_numeric(clean[name], errors="coerce")
        elif declared_type in {"string", "category"}:
            clean[name] = clean[name].astype("string").str.strip()
    return clean


def _validate_required_columns(frame: pd.DataFrame, schema: dict[str, Any]) -> None:
    missing = [
        column
        for column, spec in schema["columns"].items()
        if spec.get("required", False) and column not in frame.columns
    ]
    if missing:
        raise ValidationError(f"Missing required columns: {', '.join(missing)}")


def _validate_values(frame: pd.DataFrame, schema: dict[str, Any]) -> None:
    for name, spec in schema["columns"].items():
        if spec.get("required", False) and frame[name].isna().any():
            raise ValidationError(f"Column '{name}' contains missing or invalid values")
        if "min" in spec and (frame[name] < spec["min"]).any():
            raise ValidationError(f"Column '{name}' contains values below {spec['min']}")
        if "max" in spec and (frame[name] > spec["max"]).any():
            raise ValidationError(f"Column '{name}' contains values above {spec['max']}")
        if "allowed_values" in spec:
            allowed = set(spec["allowed_values"])
            observed = set(frame[name].dropna().astype(str))
            unexpected = sorted(observed - allowed)
            if unexpected:
                raise ValidationError(f"Column '{name}' contains unexpected values: {unexpected}")


def load_clean_validate(
    raw_path: Path,
    schema: dict[str, Any],
    dataset: dict[str, Any] | None = None,
) -> pd.DataFrame:
    frame = pd.read_csv(raw_path)
    if dataset is not None:
        frame = _normalize_openaq_frame(frame, dataset)
    _validate_required_columns(frame, schema)
    for column, spec in schema["columns"].items():
        if not spec.get("required", False) and column not in frame.columns:
            frame[column] = pd.NA
    frame = frame[schema_columns(schema)]
    frame = _coerce_column_types(frame, schema)
    _validate_values(frame, schema)

    primary_key = schema.get("primary_key", [])
    if primary_key:
        frame = frame.drop_duplicates(subset=primary_key, keep="last")

    return frame.sort_values(["timestamp", "station_id", "pollutant"]).reset_index(drop=True)


def build_repository() -> dict[str, Any]:
    ensure_data_directories()
    dataset = load_dataset_metadata()
    schema = load_schema()

    raw_path = PROJECT_ROOT / dataset["raw_file"]
    processed_path = PROJECT_ROOT / dataset["processed_file"]
    processed_path.parent.mkdir(parents=True, exist_ok=True)

    clean = load_clean_validate(raw_path, schema, dataset)
    clean.to_parquet(processed_path, index=False)

    files = [
        _file_record("raw", raw_path, "csv"),
        _file_record("processed", processed_path, "parquet"),
    ]
    upsert_catalog(dataset, schema, files)

    return {
        "dataset_id": dataset["dataset_id"],
        "version": dataset["version"],
        "rows": len(clean),
        "processed_file": str(processed_path.relative_to(PROJECT_ROOT)),
        "files": files,
    }


def _file_record(role: str, path: Path, file_format: str) -> dict[str, Any]:
    return {
        "role": role,
        "path": str(path.relative_to(PROJECT_ROOT)),
        "format": file_format,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def processed_path(dataset_id: str, version: str) -> Path:
    return PROCESSED_DIR / dataset_id / version / "observations.parquet"
