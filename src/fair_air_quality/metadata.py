import json
from pathlib import Path
from typing import Any

import yaml

from fair_air_quality.config import METADATA_DIR


def load_dataset_metadata(path: Path | None = None) -> dict[str, Any]:
    metadata_path = path or METADATA_DIR / "dataset.json"
    with metadata_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_schema(path: Path | None = None) -> dict[str, Any]:
    schema_path = path or METADATA_DIR / "schema.yaml"
    with schema_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def schema_columns(schema: dict[str, Any]) -> list[str]:
    return list(schema["columns"].keys())

