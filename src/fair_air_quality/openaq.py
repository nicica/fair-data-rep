import gzip
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from fair_air_quality.config import RAW_DIR

OPENAQ_ARCHIVE_BASE_URL = "https://openaq-data-archive.s3.amazonaws.com"


@dataclass(frozen=True)
class OpenAQArchiveFile:
    location_id: int
    year: int
    month: int
    day: int

    @property
    def stem(self) -> str:
        return f"openaq_location_{self.location_id}_{self.year}{self.month:02d}{self.day:02d}"

    @property
    def archive_path(self) -> str:
        return (
            "records/csv.gz/"
            f"locationid={self.location_id}/"
            f"year={self.year}/"
            f"month={self.month:02d}/"
            f"location-{self.location_id}-{self.year}{self.month:02d}{self.day:02d}.csv.gz"
        )

    @property
    def url(self) -> str:
        return f"{OPENAQ_ARCHIVE_BASE_URL}/{self.archive_path}"


def download_archive_csv(
    location_id: int,
    year: int,
    month: int,
    day: int,
    raw_dir: Path = RAW_DIR,
) -> Path:
    archive = OpenAQArchiveFile(location_id=location_id, year=year, month=month, day=day)
    raw_dir.mkdir(parents=True, exist_ok=True)
    gzip_path = raw_dir / f"{archive.stem}.csv.gz"
    csv_path = raw_dir / f"{archive.stem}.csv"

    with urllib.request.urlopen(archive.url, timeout=60) as response:
        with gzip_path.open("wb") as output:
            shutil.copyfileobj(response, output)

    with gzip.open(gzip_path, "rb") as compressed:
        with csv_path.open("wb") as output:
            shutil.copyfileobj(compressed, output)

    gzip_path.unlink()
    return csv_path
