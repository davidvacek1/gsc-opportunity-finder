from pathlib import Path

from gsc_opportunity_finder.analyzer import (
    build_report,
    classify_content_type,
    classify_intent,
    expected_ctr,
    load_gsc_csv,
    parse_ctr,
)


FIXTURES = Path(__file__).resolve().parents[1] / "examples"


def test_parse_ctr_accepts_percent_and_decimal() -> None:
    assert parse_ctr("4.2%") == 0.042
    assert parse_ctr("0.042") == 0.042
    assert parse_ctr("4,2%") == 0.042
    assert parse_ctr(4.2) == 0.042


def test_classification_helpers() -> None:
    assert classify_intent("jak vybrat boty") == "informational"
    assert classify_intent("how to clean running shoes") == "informational"
    assert classify_intent("koupit boty") == "transactional"
    assert classify_intent("running shoes sale") == "transactional"
    assert classify_intent("best running shoes") == "commercial"
    assert classify_intent("Example Brand shoes", [r"example brand"]) == "navigational"
    assert classify_content_type("https://example.com/blog/test") == "blog"
    assert classify_content_type("https://example.com/product/shoe") == "product"


def test_expected_ctr_curve() -> None:
    assert expected_ctr(1.2) == 0.193
    assert expected_ctr(6.9) == 0.038
    assert expected_ctr(12.0) == 0.015
    assert expected_ctr(22.0) == 0.005


def test_build_report_finds_core_sections() -> None:
    current = load_gsc_csv(FIXTURES / "current.csv")
    previous = load_gsc_csv(FIXTURES / "previous.csv")
    report = build_report(current, previous, brand_patterns=[r"example brand"], min_impressions=100)

    assert report["summary"]["rows"] == 10
    assert report["quick_wins"]
    assert report["cannibalization"]
    assert report["content_decay"]
    assert report["ctr_anomalies"]["underperformers"]
    assert report["ctr_anomalies"]["overperformers"]
    assert report["uqc"]
    assert all("example brand" not in item["query"].lower() for item in report["quick_wins"])
