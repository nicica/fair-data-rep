from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
METADATA_DIR = DATA_DIR / "metadata"
PROCESSED_DIR = DATA_DIR / "processed"
CATALOG_PATH = DATA_DIR / "catalog.sqlite"


def ensure_data_directories() -> None:
    for path in (RAW_DIR, METADATA_DIR, PROCESSED_DIR):
        path.mkdir(parents=True, exist_ok=True)

