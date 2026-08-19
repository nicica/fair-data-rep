import argparse
import json
from typing import Sequence

import uvicorn

from fair_air_quality.openaq import download_archive_csv
from fair_air_quality.pipeline import build_repository


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="FAIR air quality repository tools")
    subcommands = parser.add_subparsers(dest="command", required=True)

    subcommands.add_parser("build", help="Clean CSV data, write Parquet, and refresh SQLite metadata")

    fetch = subcommands.add_parser("fetch-openaq", help="Download a public OpenAQ archive CSV")
    fetch.add_argument("--location-id", type=int, default=2178)
    fetch.add_argument("--year", type=int, default=2022)
    fetch.add_argument("--month", type=int, default=5)
    fetch.add_argument("--day", type=int, default=3)

    serve = subcommands.add_parser("serve", help="Run the FastAPI application with Uvicorn")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "build":
        result = build_repository()
        print(json.dumps(result, indent=2))
    elif args.command == "fetch-openaq":
        path = download_archive_csv(args.location_id, args.year, args.month, args.day)
        print(json.dumps({"raw_file": str(path)}, indent=2))
    elif args.command == "serve":
        uvicorn.run(
            "fair_air_quality.api:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
        )


if __name__ == "__main__":
    main()
