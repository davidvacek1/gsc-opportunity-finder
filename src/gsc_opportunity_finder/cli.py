from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from .analyzer import build_report, load_gsc_csv, report_to_csv_rows, report_to_json, report_to_markdown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gsc-opportunity-finder",
        description="Find SEO opportunities in Google Search Console CSV exports.",
    )
    parser.add_argument("current", help="Current-period GSC CSV export.")
    parser.add_argument("--previous", help="Previous-period GSC CSV export for content decay detection.")
    parser.add_argument(
        "--brand-pattern",
        action="append",
        default=[],
        help="Regex pattern for branded/navigational queries. Can be repeated.",
    )
    parser.add_argument("--min-impressions", type=float, default=100, help="Minimum impressions threshold.")
    parser.add_argument("--limit", type=int, default=25, help="Maximum rows per report section.")
    parser.add_argument(
        "--format",
        choices=("markdown", "json", "csv"),
        default="markdown",
        help="Output format.",
    )
    parser.add_argument("-o", "--output", help="Output file. Defaults to stdout.")
    args = parser.parse_args(argv)

    current_rows = load_gsc_csv(args.current)
    previous_rows = load_gsc_csv(args.previous) if args.previous else None
    report = build_report(
        current_rows,
        previous_rows=previous_rows,
        brand_patterns=args.brand_pattern,
        min_impressions=args.min_impressions,
        limit=args.limit,
    )

    if args.format == "json":
        payload = report_to_json(report)
    elif args.format == "csv":
        payload = csv_payload(report)
    else:
        payload = report_to_markdown(report)

    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 0


def csv_payload(report: dict) -> str:
    rows = report_to_csv_rows(report)
    if not rows:
        return "section\n"
    fieldnames = sorted({key for row in rows for key in row})
    from io import StringIO

    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


if __name__ == "__main__":
    raise SystemExit(main())
