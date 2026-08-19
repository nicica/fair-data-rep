import json
import sqlite3
from pathlib import Path
from typing import Any

from fair_air_quality.config import CATALOG_PATH


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS datasets (
    dataset_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    publisher TEXT NOT NULL,
    license TEXT NOT NULL,
    keywords_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS versions (
    dataset_id TEXT NOT NULL,
    version TEXT NOT NULL,
    created TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    PRIMARY KEY (dataset_id, version),
    FOREIGN KEY (dataset_id) REFERENCES datasets(dataset_id)
);

CREATE TABLE IF NOT EXISTS files (
    file_id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id TEXT NOT NULL,
    version TEXT NOT NULL,
    role TEXT NOT NULL,
    path TEXT NOT NULL,
    format TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    FOREIGN KEY (dataset_id, version) REFERENCES versions(dataset_id, version)
);

CREATE TABLE IF NOT EXISTS variables (
    dataset_id TEXT NOT NULL,
    version TEXT NOT NULL,
    name TEXT NOT NULL,
    data_type TEXT NOT NULL,
    required INTEGER NOT NULL,
    description TEXT NOT NULL,
    constraints_json TEXT NOT NULL,
    PRIMARY KEY (dataset_id, version, name),
    FOREIGN KEY (dataset_id, version) REFERENCES versions(dataset_id, version)
);
"""


def connect(path: Path = CATALOG_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_catalog(path: Path = CATALOG_PATH) -> None:
    with connect(path) as connection:
        connection.executescript(SCHEMA_SQL)


def upsert_catalog(
    dataset: dict[str, Any],
    schema: dict[str, Any],
    files: list[dict[str, Any]],
    path: Path = CATALOG_PATH,
) -> None:
    initialize_catalog(path)
    dataset_id = dataset["dataset_id"]
    version = dataset["version"]
    with connect(path) as connection:
        connection.execute(
            """
            INSERT INTO datasets(dataset_id, title, description, publisher, license, keywords_json)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_id) DO UPDATE SET
                title=excluded.title,
                description=excluded.description,
                publisher=excluded.publisher,
                license=excluded.license,
                keywords_json=excluded.keywords_json
            """,
            (
                dataset_id,
                dataset["title"],
                dataset["description"],
                dataset["publisher"],
                dataset["license"],
                json.dumps(dataset.get("keywords", [])),
            ),
        )
        connection.execute(
            """
            INSERT INTO versions(dataset_id, version, created, provenance_json)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(dataset_id, version) DO UPDATE SET
                created=excluded.created,
                provenance_json=excluded.provenance_json
            """,
            (
                dataset_id,
                version,
                dataset["created"],
                json.dumps(dataset.get("provenance", {})),
            ),
        )
        connection.execute(
            "DELETE FROM files WHERE dataset_id = ? AND version = ?",
            (dataset_id, version),
        )
        connection.executemany(
            """
            INSERT INTO files(dataset_id, version, role, path, format, bytes, sha256)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    dataset_id,
                    version,
                    item["role"],
                    item["path"],
                    item["format"],
                    item["bytes"],
                    item["sha256"],
                )
                for item in files
            ],
        )
        connection.execute(
            "DELETE FROM variables WHERE dataset_id = ? AND version = ?",
            (dataset_id, version),
        )
        for name, spec in schema["columns"].items():
            constraints = {
                key: value
                for key, value in spec.items()
                if key not in {"type", "required", "description"}
            }
            connection.execute(
                """
                INSERT INTO variables(
                    dataset_id, version, name, data_type, required, description, constraints_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id,
                    version,
                    name,
                    spec["type"],
                    int(bool(spec.get("required", False))),
                    spec.get("description", ""),
                    json.dumps(constraints),
                ),
            )


def fetch_all(query: str, parameters: tuple[Any, ...] = (), path: Path = CATALOG_PATH) -> list[dict[str, Any]]:
    with connect(path) as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]

