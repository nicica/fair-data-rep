import gzip
import io
from pathlib import Path

import pandas as pd
import pytest

from fair_air_quality import openaq
from fair_air_quality.pipeline import ValidationError, load_clean_validate


def test_load_clean_validate_deduplicates_primary_key(tmp_path: Path) -> None:
    raw = tmp_path / "observations.csv"
    raw.write_text(
        "\n".join(
            [
                "station_id,station_name,city,country,latitude,longitude,timestamp,pollutant,value,unit,quality_flag,source",
                "BG-001,Stari Grad,Belgrade,Serbia,44.8,20.4,2026-01-01T00:00:00Z,PM2.5,20,ug/m3,valid,test",
                "BG-001,Stari Grad,Belgrade,Serbia,44.8,20.4,2026-01-01T00:00:00Z,PM2.5,21,ug/m3,valid,test",
            ]
        ),
        encoding="utf-8",
    )
    schema = _schema()

    frame = load_clean_validate(raw, schema)

    assert len(frame) == 1
    assert frame.loc[0, "value"] == 21
    assert pd.api.types.is_datetime64_any_dtype(frame["timestamp"])


def test_load_clean_validate_rejects_unexpected_pollutant(tmp_path: Path) -> None:
    raw = tmp_path / "observations.csv"
    raw.write_text(
        "\n".join(
            [
                "station_id,station_name,city,country,latitude,longitude,timestamp,pollutant,value,unit,quality_flag,source",
                "BG-001,Stari Grad,Belgrade,Serbia,44.8,20.4,2026-01-01T00:00:00Z,BAD,20,ug/m3,valid,test",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        load_clean_validate(raw, _schema())


def test_load_clean_validate_normalizes_openaq_archive_csv(tmp_path: Path) -> None:
    raw = tmp_path / "openaq.csv"
    raw.write_text(
        "\n".join(
            [
                "location_id,sensors_id,location,datetime,lat,lon,parameter,units,value",
                "2178,3920,Del Norte-2178,2022-05-03T01:00:00-06:00,35.1353,-106.584702,pm25,\u00b5g/m\u00b3,6.0",
                "2178,3919,Del Norte-2178,2022-05-03T01:00:00-06:00,35.1353,-106.584702,pm10,\u00b5g/m\u00b3,31.0",
            ]
        ),
        encoding="utf-8",
    )
    dataset = {
        "provenance": {
            "city": "Albuquerque",
            "country": "United States",
            "download_url": "https://example.test/openaq.csv.gz",
        }
    }

    frame = load_clean_validate(raw, _schema(), dataset)

    assert list(frame["station_id"]) == ["openaq-2178", "openaq-2178"]
    assert set(frame["pollutant"]) == {"PM2.5", "PM10"}
    assert set(frame["unit"]) == {"ug/m3"}
    assert set(frame["city"]) == {"Albuquerque"}
    assert set(frame["country"]) == {"United States"}
    assert set(frame["source"]) == {"OpenAQ"}
    assert set(frame["source_url"]) == {"https://example.test/openaq.csv.gz"}
    assert pd.api.types.is_datetime64_any_dtype(frame["timestamp"])


def test_download_archive_csv_writes_decompressed_csv_and_removes_gzip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str] = {}
    csv_payload = b"location_id,value\n2178,6.0\n"
    compressed = gzip.compress(csv_payload)

    class Response(io.BytesIO):
        def __enter__(self) -> "Response":
            return self

        def __exit__(self, *args: object) -> None:
            self.close()

    def fake_urlopen(url: str, timeout: int) -> Response:
        captured["url"] = url
        captured["timeout"] = str(timeout)
        return Response(compressed)

    monkeypatch.setattr(openaq.urllib.request, "urlopen", fake_urlopen)

    csv_path = openaq.download_archive_csv(2178, 2022, 5, 3, raw_dir=tmp_path)

    assert csv_path == tmp_path / "openaq_location_2178_20220503.csv"
    assert csv_path.read_bytes() == csv_payload
    assert not (tmp_path / "openaq_location_2178_20220503.csv.gz").exists()
    assert captured["url"].endswith(
        "/records/csv.gz/locationid=2178/year=2022/month=05/location-2178-20220503.csv.gz"
    )
    assert captured["timeout"] == "60"


def _schema() -> dict:
    columns = {
        "station_id": {"type": "string", "required": True},
        "station_name": {"type": "string", "required": True},
        "city": {"type": "string", "required": True},
        "country": {"type": "string", "required": True},
        "latitude": {"type": "float", "required": True, "min": -90, "max": 90},
        "longitude": {"type": "float", "required": True, "min": -180, "max": 180},
        "timestamp": {"type": "datetime", "required": True},
        "pollutant": {"type": "category", "required": True, "allowed_values": ["PM2.5", "PM10"]},
        "value": {"type": "float", "required": True, "min": 0},
        "unit": {"type": "string", "required": True},
        "quality_flag": {"type": "category", "required": True, "allowed_values": ["valid"]},
        "source": {"type": "string", "required": True},
        "source_url": {"type": "string", "required": False},
    }
    return {
        "dataset_id": "urban-air-quality",
        "version": "1.0.0",
        "primary_key": ["station_id", "timestamp", "pollutant"],
        "columns": columns,
    }
