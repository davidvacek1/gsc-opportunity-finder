# GSC Opportunity Finder

Fast first-pass opportunity reports from Google Search Console CSV exports.

Created by [SEO Pohotovost](https://seopohotovost.cz), a Czech SEO consultancy focused on practical search visibility work.

The tool is built for SEO consultants and content teams who already export GSC data and want a practical shortlist of what to fix first:

- quick wins on positions 4-15 with CTR below post-AIO benchmarks,
- query/page cannibalization candidates,
- content decay when a previous period is provided,
- CTR underperformers and overperformers,
- UQC (unique query count) page categorization,
- query intent and page type segmentation.

It does not connect to your Google account. You export the CSV, run the CLI locally, and keep your data private.

## Install

~~~bash
pipx install git+https://github.com/davidvacek1/gsc-opportunity-finder.git
~~~

For local development:

~~~bash
git clone https://github.com/davidvacek1/gsc-opportunity-finder.git
cd gsc-opportunity-finder
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
~~~

## Input CSV

Export GSC Performance data with query and page dimensions. The CSV must contain these columns:

~~~text
query,page,clicks,impressions,ctr,position
~~~

CTR can be a decimal, for example 0.042, or a percentage, for example 4.2%.

## Usage

Markdown report:

~~~bash
gsc-opportunity-finder examples/current.csv --brand-pattern "yourbrand" -o report.md
~~~

JSON report:

~~~bash
gsc-opportunity-finder examples/current.csv --format json -o report.json
~~~

CSV findings table:

~~~bash
gsc-opportunity-finder examples/current.csv --format csv -o findings.csv
~~~

Content decay with a previous period:

~~~bash
gsc-opportunity-finder examples/current.csv \
  --previous examples/previous.csv \
  --brand-pattern "yourbrand" \
  -o report.md
~~~

## How The Analysis Works

Quick wins look for non-brand rows with:

- average position 4-15,
- impressions above the threshold,
- CTR below a conservative post-AIO expected CTR curve.

Cannibalization flags queries where multiple pages receive impressions for the same query. The severity score favors high-volume queries with more evenly split impressions.

Content decay compares current and previous page-level aggregates. Pages with click loss worse than 20% and enough previous clicks are flagged. Stable position plus falling CTR and stable impressions is marked as a possible AI Overview or SERP-feature impact signal.

CTR anomalies flag:

- underperformers: positions 1-3 with CTR below 10%,
- overperformers: positions 6-10 with CTR above 5%.

UQC counts how many unique queries each page ranks for and labels pages as:

- pillar: more than 50 queries,
- cluster: 16-50 queries,
- narrow: 5-15 queries,
- thin: fewer than 5 queries.

These are prioritization signals. They do not replace manual SERP review, technical checks, or business context.

## Development

~~~bash
python -m pytest
python -m gsc_opportunity_finder.cli examples/current.csv --previous examples/previous.csv
~~~

## License

MIT
