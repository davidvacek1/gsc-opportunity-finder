from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import csv
import json
import math
import re
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse


EXPECTED_CTR_BY_POSITION = {
    1: 0.193,
    2: 0.126,
    3: 0.084,
    4: 0.059,
    5: 0.049,
    6: 0.038,
    7: 0.034,
    8: 0.030,
    9: 0.026,
    10: 0.023,
}

INTENT_PATTERNS = {
    "informational": [
        r"\bjak\b",
        r"\bhow\b",
        r"\bco je\b",
        r"\bwhat is\b",
        r"\bproc\b",
        r"\bproč\b",
        r"\bwhy\b",
        r"\bkdy\b",
        r"\bwhen\b",
        r"\bwhere\b",
        r"\bpriciny\b",
        r"\bpříčiny\b",
        r"\bpriznaky\b",
        r"\bpříznaky\b",
        r"\brecenze\b",
        r"\bzkusenosti\b",
        r"\bzkušenosti\b",
        r"\bporovnani\b",
        r"\bporovnání\b",
        r"\bnavod\b",
        r"\bnávod\b",
        r"\btipy?\b",
        r"\bfunguje\b",
    ],
    "transactional": [
        r"\bkoupit\b",
        r"\bbuy\b",
        r"\bcena\b",
        r"\bprice\b",
        r"\bsleva\b",
        r"\bdiscount\b",
        r"\bakce\b",
        r"\bsale\b",
        r"\bobjednat\b",
        r"\border\b",
        r"\beshop\b",
        r"\blevne\b",
        r"\blevně\b",
        r"\bkde koupit\b",
        r"\bvoucher\b",
        r"\bdoprava\b",
    ],
    "commercial": [
        r"\bnejlepsi\b",
        r"\bnejlepší\b",
        r"\bbest\b",
        r"\btop\b",
        r"\bvyber\b",
        r"\bvýběr\b",
        r"\bhodnoceni\b",
        r"\bhodnocení\b",
        r"\breview\b",
        r"\breviews\b",
        r"\btest\b",
        r"\bvs\.?\b",
        r"\bnebo\b",
        r"\balternativa\b",
    ],
}

CONTENT_TYPE_PATTERNS = {
    "blog": [r"/blog/", r"/clanek/", r"/clanky/", r"/magazin/", r"/poradna/"],
    "product": [r"/produkt/", r"/product/", r"/p/"],
    "category": [r"/kategorie/", r"/category/", r"/c/"],
    "landing": [r"/sluzby/", r"/services/", r"/landing/", r"/lp/"],
    "homepage": [r"^/$", r"^/index"],
}

REQUIRED_COLUMNS = {"query", "page", "clicks", "impressions", "ctr", "position"}


@dataclass(frozen=True)
class GscRow:
    query: str
    page: str
    clicks: float
    impressions: float
    ctr: float
    position: float


def load_gsc_csv(path: str | Path) -> list[GscRow]:
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("CSV file has no header row.")
        normalized = {field.strip().lower(): field for field in reader.fieldnames}
        missing = REQUIRED_COLUMNS - set(normalized)
        if missing:
            raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing))}")
        rows = []
        for raw in reader:
            rows.append(
                GscRow(
                    query=raw[normalized["query"]].strip(),
                    page=raw[normalized["page"]].strip(),
                    clicks=parse_number(raw[normalized["clicks"]]),
                    impressions=parse_number(raw[normalized["impressions"]]),
                    ctr=parse_ctr(raw[normalized["ctr"]]),
                    position=parse_number(raw[normalized["position"]]),
                )
            )
    return [row for row in rows if row.query and row.page and row.impressions > 0]


def parse_number(value: str | int | float | None) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = value.strip().replace(" ", "").replace(",", ".")
    return float(cleaned or 0)


def parse_ctr(value: str | int | float | None) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        raw = float(value)
        return raw / 100 if raw > 1 else raw
    cleaned = value.strip().replace(" ", "").replace(",", ".")
    if cleaned.endswith("%"):
        return float(cleaned[:-1] or 0) / 100
    raw = float(cleaned or 0)
    return raw / 100 if raw > 1 else raw


def expected_ctr(position: float) -> float:
    rounded = max(1, min(10, math.floor(position)))
    if position <= 10:
        return EXPECTED_CTR_BY_POSITION[rounded]
    if position <= 15:
        return 0.015
    if position <= 20:
        return 0.010
    return 0.005


def classify_intent(query: str, brand_patterns: Iterable[str] = ()) -> str:
    query_norm = normalize_text(query)
    if any(re.search(pattern, query_norm) for pattern in brand_patterns):
        return "navigational"
    for intent, patterns in INTENT_PATTERNS.items():
        if any(re.search(pattern, query_norm) for pattern in patterns):
            return intent
    return "unknown"


def classify_content_type(page: str) -> str:
    path = urlparse(page).path or "/"
    for content_type, patterns in CONTENT_TYPE_PATTERNS.items():
        if any(re.search(pattern, path, flags=re.IGNORECASE) for pattern in patterns):
            return content_type
    return "other"


def normalize_text(value: str) -> str:
    return value.strip().lower()


def find_quick_wins(
    rows: list[GscRow],
    brand_patterns: Iterable[str] = (),
    min_impressions: float = 100,
    limit: int = 25,
) -> list[dict]:
    opportunities = []
    for row in rows:
        if classify_intent(row.query, brand_patterns) == "navigational":
            continue
        benchmark = expected_ctr(row.position)
        if 4 <= row.position <= 15 and row.impressions >= min_impressions and row.ctr < benchmark:
            potential_clicks = max((benchmark - row.ctr) * row.impressions, 0)
            opportunities.append(
                {
                    "query": row.query,
                    "page": row.page,
                    "clicks": round(row.clicks, 2),
                    "impressions": round(row.impressions, 2),
                    "position": round(row.position, 2),
                    "ctr": round(row.ctr, 4),
                    "expected_ctr": round(benchmark, 4),
                    "potential_clicks": round(potential_clicks, 2),
                    "intent": classify_intent(row.query, brand_patterns),
                    "content_type": classify_content_type(row.page),
                }
            )
    return sorted(opportunities, key=lambda item: item["potential_clicks"], reverse=True)[:limit]


def find_cannibalization(rows: list[GscRow], min_impressions: float = 100, limit: int = 25) -> list[dict]:
    by_query: dict[str, list[GscRow]] = defaultdict(list)
    for row in rows:
        by_query[row.query].append(row)

    results = []
    for query, query_rows in by_query.items():
        pages = {row.page for row in query_rows if row.impressions > 0}
        total_impressions = sum(row.impressions for row in query_rows)
        if len(pages) < 2 or total_impressions < min_impressions:
            continue
        sorted_rows = sorted(query_rows, key=lambda row: row.impressions, reverse=True)
        top_share = sorted_rows[0].impressions / total_impressions if total_impressions else 0
        split_score = 1 - top_share
        position_spread = max(row.position for row in query_rows) - min(row.position for row in query_rows)
        severity_score = split_score * 70 + min(position_spread, 20) * 1.5 + min(total_impressions / 1000, 10)
        results.append(
            {
                "query": query,
                "url_count": len(pages),
                "total_impressions": round(total_impressions, 2),
                "total_clicks": round(sum(row.clicks for row in query_rows), 2),
                "top_page": sorted_rows[0].page,
                "top_page_share": round(top_share, 3),
                "position_spread": round(position_spread, 2),
                "severity": severity_label(severity_score),
                "severity_score": round(severity_score, 1),
                "pages": [
                    {
                        "page": row.page,
                        "impressions": round(row.impressions, 2),
                        "clicks": round(row.clicks, 2),
                        "position": round(row.position, 2),
                    }
                    for row in sorted_rows[:5]
                ],
            }
        )
    return sorted(results, key=lambda item: item["severity_score"], reverse=True)[:limit]


def find_ctr_anomalies(
    rows: list[GscRow],
    brand_patterns: Iterable[str] = (),
    min_impressions: float = 200,
    limit: int = 25,
) -> dict[str, list[dict]]:
    under = []
    over = []
    for row in rows:
        if row.impressions < min_impressions:
            continue
        if classify_intent(row.query, brand_patterns) == "navigational":
            continue
        item = {
            "query": row.query,
            "page": row.page,
            "impressions": round(row.impressions, 2),
            "clicks": round(row.clicks, 2),
            "position": round(row.position, 2),
            "ctr": round(row.ctr, 4),
            "intent": classify_intent(row.query, brand_patterns),
            "content_type": classify_content_type(row.page),
        }
        if row.position <= 3 and row.ctr < 0.10:
            under.append(item)
        if 6 <= row.position <= 10 and row.ctr > 0.05:
            over.append(item)
    return {
        "underperformers": sorted(under, key=lambda item: item["impressions"], reverse=True)[:limit],
        "overperformers": sorted(over, key=lambda item: item["clicks"], reverse=True)[:limit],
    }


def analyze_uqc(rows: list[GscRow], min_query_impressions: float = 10, limit: int = 50) -> list[dict]:
    by_page: dict[str, list[GscRow]] = defaultdict(list)
    for row in rows:
        if row.impressions >= min_query_impressions:
            by_page[row.page].append(row)

    results = []
    for page, page_rows in by_page.items():
        unique_queries = len({row.query for row in page_rows})
        if unique_queries > 50:
            category = "pillar"
        elif unique_queries > 15:
            category = "cluster"
        elif unique_queries >= 5:
            category = "narrow"
        else:
            category = "thin"
        top_queries = sorted(page_rows, key=lambda row: row.impressions, reverse=True)[:5]
        results.append(
            {
                "page": page,
                "unique_queries": unique_queries,
                "category": category,
                "total_impressions": round(sum(row.impressions for row in page_rows), 2),
                "total_clicks": round(sum(row.clicks for row in page_rows), 2),
                "avg_position": round(sum(row.position for row in page_rows) / len(page_rows), 2),
                "top_queries": [row.query for row in top_queries],
            }
        )
    return sorted(results, key=lambda item: item["unique_queries"], reverse=True)[:limit]


def analyze_decay(
    current_rows: list[GscRow],
    previous_rows: list[GscRow],
    min_previous_clicks: float = 50,
    limit: int = 25,
) -> list[dict]:
    current = aggregate_by_page(current_rows)
    previous = aggregate_by_page(previous_rows)
    results = []
    for page, previous_metrics in previous.items():
        if previous_metrics["clicks"] < min_previous_clicks:
            continue
        current_metrics = current.get(page, {"clicks": 0, "impressions": 0, "position_sum": 0, "rows": 0, "ctr_sum": 0})
        click_change_pct = pct_change(current_metrics["clicks"], previous_metrics["clicks"])
        impression_change_pct = pct_change(current_metrics["impressions"], previous_metrics["impressions"])
        if click_change_pct > -20:
            continue
        current_position = avg_position(current_metrics)
        previous_position = avg_position(previous_metrics)
        current_ctr = avg_ctr(current_metrics)
        previous_ctr = avg_ctr(previous_metrics)
        aio_candidate = (
            abs(current_position - previous_position) < 1
            and current_ctr < previous_ctr * 0.8
            and current_metrics["impressions"] >= previous_metrics["impressions"] * 0.9
        )
        results.append(
            {
                "page": page,
                "clicks_current": round(current_metrics["clicks"], 2),
                "clicks_previous": round(previous_metrics["clicks"], 2),
                "click_change_pct": round(click_change_pct, 1),
                "impressions_current": round(current_metrics["impressions"], 2),
                "impressions_previous": round(previous_metrics["impressions"], 2),
                "impression_change_pct": round(impression_change_pct, 1),
                "position_current": round(current_position, 2),
                "position_previous": round(previous_position, 2),
                "ctr_current": round(current_ctr, 4),
                "ctr_previous": round(previous_ctr, 4),
                "severity": decay_severity(click_change_pct),
                "aio_candidate": aio_candidate,
            }
        )
    return sorted(results, key=lambda item: item["click_change_pct"])[:limit]


def aggregate_by_page(rows: list[GscRow]) -> dict[str, dict[str, float]]:
    aggregated: dict[str, dict[str, float]] = defaultdict(
        lambda: {"clicks": 0, "impressions": 0, "position_sum": 0, "ctr_sum": 0, "rows": 0}
    )
    for row in rows:
        item = aggregated[row.page]
        item["clicks"] += row.clicks
        item["impressions"] += row.impressions
        item["position_sum"] += row.position
        item["ctr_sum"] += row.ctr
        item["rows"] += 1
    return dict(aggregated)


def avg_position(metrics: dict[str, float]) -> float:
    return metrics["position_sum"] / metrics["rows"] if metrics["rows"] else 0.0


def avg_ctr(metrics: dict[str, float]) -> float:
    return metrics["ctr_sum"] / metrics["rows"] if metrics["rows"] else 0.0


def pct_change(current: float, previous: float) -> float:
    baseline = previous if previous else 1
    return (current - previous) / baseline * 100


def severity_label(score: float) -> str:
    if score >= 45:
        return "high"
    if score >= 25:
        return "medium"
    return "low"


def decay_severity(click_change_pct: float) -> str:
    if click_change_pct < -70:
        return "emergency"
    if click_change_pct < -40:
        return "critical"
    return "warning"


def build_report(
    current_rows: list[GscRow],
    previous_rows: list[GscRow] | None = None,
    brand_patterns: Iterable[str] = (),
    min_impressions: float = 100,
    limit: int = 25,
) -> dict:
    anomalies = find_ctr_anomalies(
        current_rows,
        brand_patterns=brand_patterns,
        min_impressions=max(200, min_impressions),
        limit=limit,
    )
    report = {
        "summary": {
            "rows": len(current_rows),
            "total_clicks": round(sum(row.clicks for row in current_rows), 2),
            "total_impressions": round(sum(row.impressions for row in current_rows), 2),
            "weighted_ctr": round(weighted_ctr(current_rows), 4),
            "avg_position": round(sum(row.position for row in current_rows) / len(current_rows), 2)
            if current_rows
            else 0,
        },
        "quick_wins": find_quick_wins(
            current_rows,
            brand_patterns=brand_patterns,
            min_impressions=min_impressions,
            limit=limit,
        ),
        "cannibalization": find_cannibalization(current_rows, min_impressions=min_impressions, limit=limit),
        "ctr_anomalies": anomalies,
        "uqc": analyze_uqc(current_rows, limit=limit),
        "content_decay": [],
    }
    if previous_rows:
        report["content_decay"] = analyze_decay(current_rows, previous_rows, limit=limit)
    return report


def weighted_ctr(rows: list[GscRow]) -> float:
    impressions = sum(row.impressions for row in rows)
    clicks = sum(row.clicks for row in rows)
    return clicks / impressions if impressions else 0.0


def report_to_json(report: dict) -> str:
    return json.dumps(report, indent=2, ensure_ascii=False)


def report_to_markdown(report: dict) -> str:
    lines = [
        "# GSC Opportunity Report",
        "",
        "## Summary",
        "",
        f"- Rows analyzed: {report['summary']['rows']}",
        f"- Clicks: {report['summary']['total_clicks']}",
        f"- Impressions: {report['summary']['total_impressions']}",
        f"- Weighted CTR: {report['summary']['weighted_ctr']:.2%}",
        f"- Average position: {report['summary']['avg_position']}",
        "",
    ]
    add_table(
        lines,
        "Quick Wins",
        report["quick_wins"],
        ["query", "page", "position", "ctr", "expected_ctr", "potential_clicks", "intent", "content_type"],
    )
    add_table(
        lines,
        "Cannibalization",
        report["cannibalization"],
        ["query", "url_count", "total_impressions", "top_page_share", "severity", "top_page"],
    )
    add_table(
        lines,
        "Content Decay",
        report["content_decay"],
        ["page", "clicks_previous", "clicks_current", "click_change_pct", "severity", "aio_candidate"],
    )
    add_table(
        lines,
        "CTR Underperformers",
        report["ctr_anomalies"]["underperformers"],
        ["query", "page", "position", "ctr", "impressions", "intent"],
    )
    add_table(
        lines,
        "CTR Overperformers",
        report["ctr_anomalies"]["overperformers"],
        ["query", "page", "position", "ctr", "clicks", "intent"],
    )
    add_table(
        lines,
        "UQC",
        report["uqc"],
        ["page", "unique_queries", "category", "total_impressions", "total_clicks", "avg_position"],
    )
    return "\n".join(lines).rstrip() + "\n"


def add_table(lines: list[str], title: str, rows: list[dict], columns: list[str]) -> None:
    lines.extend([f"## {title}", ""])
    if not rows:
        lines.extend(["No candidates found.", ""])
        return
    lines.append("| " + " | ".join(columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
    for row in rows:
        values = [markdown_value(row.get(column, "")) for column in columns]
        lines.append("| " + " | ".join(values) + " |")
    lines.append("")


def markdown_value(value: object) -> str:
    if isinstance(value, float):
        return str(round(value, 4))
    return str(value).replace("|", "\\|").replace("\n", " ")


def report_to_csv_rows(report: dict) -> list[dict]:
    rows = []
    for section in ("quick_wins", "cannibalization", "content_decay", "uqc"):
        for item in report[section]:
            row = {"section": section}
            row.update(flatten_item(item))
            rows.append(row)
    for anomaly_type, items in report["ctr_anomalies"].items():
        for item in items:
            row = {"section": f"ctr_{anomaly_type}"}
            row.update(flatten_item(item))
            rows.append(row)
    return rows


def flatten_item(item: dict) -> dict:
    flat = {}
    for key, value in item.items():
        if isinstance(value, (list, dict)):
            flat[key] = json.dumps(value, ensure_ascii=False)
        else:
            flat[key] = value
    return flat
