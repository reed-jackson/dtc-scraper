#!/usr/bin/env python3

from __future__ import annotations

import argparse
import csv
import html
import re
import sys
import urllib.request
from collections.abc import Iterable
from html.parser import HTMLParser
from pathlib import Path


DEFAULT_URL = "https://www.snapon.com/EN/US/Diagnostics/OffNav/Diagnostic-Trouble-Codes"
DEFAULT_OUTPUT = Path("snapon_dtc_codes.csv")
CODE_PATTERN = re.compile(r"\b([PBCU][0-9A-Z]{4})\s*[-\u2010-\u2015]\s*(.+?)\s*$")


class VisibleTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        text = data.strip()
        if text:
            self._chunks.append(text)

    def get_lines(self) -> list[str]:
        return self._chunks


def fetch_html(url: str, timeout: int = 30) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; SnaponDtcScraper/1.0)",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def load_html(args: argparse.Namespace) -> str:
    if args.html_file:
        return Path(args.html_file).read_text(encoding="utf-8")
    return fetch_html(args.url, timeout=args.timeout)


def normalize_line(line: str) -> str:
    normalized = html.unescape(line).replace("\xa0", " ")
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def extract_text_lines(raw_html: str) -> list[str]:
    parser = VisibleTextExtractor()
    parser.feed(raw_html)
    return [normalize_line(line) for line in parser.get_lines()]


def parse_dtc_rows(lines: Iterable[str]) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in lines:
        match = CODE_PATTERN.search(line)
        if not match:
            continue
        code, name = match.groups()
        rows[code] = name.strip()
    return rows


def read_existing_rows(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            return {}
        if {"code", "name"} - set(reader.fieldnames):
            raise ValueError(f"{path} must have CSV headers: code,name")

        return {
            row["code"].strip(): row["name"].strip()
            for row in reader
            if row.get("code") and row.get("name")
        }


def write_rows(path: Path, rows: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["code", "name"])
        writer.writeheader()
        for code in sorted(rows):
            writer.writerow({"code": code, "name": rows[code]})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scrape Snap-on DTC codes and upsert them into a CSV."
    )
    parser.add_argument("--url", default=DEFAULT_URL, help="URL to scrape")
    parser.add_argument(
        "--html-file",
        help="Read HTML from a local file instead of fetching the URL",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Output CSV path (default: snapon_dtc_codes.csv)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="HTTP timeout in seconds when fetching the page",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    output_path = Path(args.output)

    try:
        raw_html = load_html(args)
        lines = extract_text_lines(raw_html)
        scraped_rows = parse_dtc_rows(lines)
        if not scraped_rows:
            print("No DTC rows were found in the provided HTML.", file=sys.stderr)
            return 1

        merged_rows = read_existing_rows(output_path)
        merged_rows.update(scraped_rows)
        write_rows(output_path, merged_rows)
    except Exception as exc:
        print(f"Scrape failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"Wrote {len(scraped_rows)} scraped rows to {output_path} "
        f"({len(merged_rows)} total after upsert)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
