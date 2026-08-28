# 🎾 Tennis Pricing Latency Analysis

[![dbt CI](https://github.com/shikinel/tennis-pricing-latency-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/shikinel/tennis-pricing-latency-analysis/actions/workflows/ci.yml)

End-to-end analysis of pricing-feed latency across two anonymized tennis data platforms using dbt, DuckDB, and Streamlit.

> **Public portfolio version:** the analytical logic is adapted from a real-world business case, but all company identifiers, internal infrastructure, credentials, URLs and proprietary source records have been removed. The repository runs entirely on synthetic demo data.

## Business question

**Does a newly introduced platform provide equivalent tennis price movements faster than a legacy platform?**

A direct timestamp comparison would be misleading because two feeds can differ in coverage, contain bad or repeated observations, experience reliability gaps, or publish the same market movement more than once. The analysis therefore compares **matched price transitions** after explicit data-quality and feed-health checks.

## What this project demonstrates

- data profiling and quality-rule design;
- SQL transformations and layered modelling with **dbt**;
- analytical storage with **DuckDB**;
- heartbeat-based reliability filtering;
- comparable-series construction across two feeds;
- one-to-one matching of equivalent price transitions;
- aggregation from selection-level changes to market-level events;
- decision-oriented reporting with **Streamlit** and **Plotly**.

## Generalized findings from the original analysis

The confidential source analysis used roughly **750k price observations**. After cleaning, matching and reliability checks:

- combined transition-matching coverage was approximately **91%**;
- the new platform showed a median advantage of roughly **0.22 seconds**;
- it published first in roughly **58%** of matched market events;
- most segments favored the new platform, but one segment behaved very differently and materially changed the aggregate mean.

That last point was important: the result supported **further validation and a phased migration**, not an unconditional switch.

> These figures are intentionally rounded and generalized. The synthetic public dataset is designed to reproduce the methodology and code path, not the confidential production metrics.

## Analytical workflow

```mermaid
flowchart TD
    A[Synthetic source tables] --> B[dbt staging]
    B --> C[Quality classification]
    B --> D[Heartbeat reliability checks]
    C --> E[Clean price observations]
    D --> E
    E --> F[Comparable series]
    F --> G[Price-change detection]
    G --> H[Mutual-nearest transition matching]
    H --> I[Market-level event aggregation]
    I --> J[Analytical marts]
    J --> K[Streamlit dashboard]
```

## Matching methodology

For each platform and comparable selection series, the pipeline detects transitions:

```text
previous price → new price
```

Two transitions are candidate matches when they share the same:

- match;
- market;
- market type;
- selection;
- previous price;
- new price;

and occur within a **five-second** matching window.

When more than one candidate exists, the model keeps only **mutually nearest** updates. Each update can therefore participate in at most one pair.

Latency is defined as:

```text
legacy platform timestamp − new platform timestamp
```

So:

- positive → new platform was earlier;
- negative → legacy platform was earlier;
- zero → both were recorded at the same timestamp.

## Why a five-second window?

In the original analysis, multiple thresholds were compared. Coverage increased substantially between two and five seconds, while extending the threshold further produced only a small incremental gain and did not materially change the headline result.

The five-second threshold was therefore used as a practical balance between **coverage** and **matching ambiguity**.

## Data-quality logic

Before latency is calculated, the pipeline identifies and handles:

- missing prices;
- prices outside the expected probability range;
- exact duplicates;
- conflicting values at the same timestamp;
- heartbeat gaps indicating unreliable feed periods.

The synthetic seeds deliberately contain a few examples of these problems so the public project exercises the same cleaning logic without exposing original records.

## Project structure

```text
.
├── dashboard/
│   └── app.py
├── data/
│   └── README.md
├── models/
│   ├── staging/
│   ├── intermediate/
│   └── marts/
├── notebooks/
│   └── 01_public_analysis_walkthrough.ipynb
├── scripts/
│   └── generate_synthetic_data.py
├── tests/
│   └── assert_matched_pairs_within_five_seconds.sql
├── seeds/
│   ├── competition.csv
│   ├── event_states.csv
│   ├── heartbeat.csv
│   ├── market_type.csv
│   ├── price.csv
│   ├── selection_type.csv
│   └── source.csv
├── .gitignore
├── dbt_project.yml
├── profiles.yml
├── requirements.txt
└── README.md
```

## dbt layers

### Staging

Typed and consistently named views over the synthetic source tables.

### Intermediate

The main analytical logic lives here:

- `int_heartbeat_invalid_intervals` — detects feed-health gaps longer than two seconds;
- `int_price_records_classified` — attaches quality and duplicate flags;
- `int_prices_clean` — retains reliable, valid observations;
- `int_comparable_price_series` — keeps selection series available on both platforms;
- `int_price_changes` — detects real price transitions;
- `int_price_change_pairs` — performs one-to-one mutual-nearest matching.

### Marts

- `fct_matched_market_events` — one row per matched market-level event;
- `mart_data_quality_summary` — dashboard-ready quality, reliability and matching metrics.

## Testing and CI

`dbt build` runs the model DAG together with schema tests and the custom assertion that no matched transition exceeds the five-second analytical window. A GitHub Actions workflow repeats the synthetic-data generation and dbt build on every push to `main` and on pull requests.

## Dashboard

The Streamlit application contains three sections:

**Overview**
- matched market events;
- median platform advantage;
- new-platform win rate;
- absolute latency distribution.

**Performance breakdown**
- segment-level median advantage;
- segment-level win rate;
- competition and market-type filters.

**Data quality**
- clean vs. excluded observations;
- primary exclusion reasons;
- heartbeat reliability;
- matching coverage.

## Run locally

### 1. Create and activate an environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Optional: regenerate the synthetic input

The repository already contains generated synthetic seeds. To recreate them:

```bash
python scripts/generate_synthetic_data.py
```

### 4. Build and test the dbt project

```bash
dbt build --profiles-dir .
```

This creates the local analytical database:

```text
data/analytics.duckdb
```

### 5. Start the dashboard

```bash
streamlit run dashboard/app.py
```

### 6. Optional: explore the final marts in Jupyter

```bash
jupyter lab
```

## Tech stack

`Python` · `SQL` · `dbt` · `DuckDB` · `pandas` · `Plotly` · `Streamlit` · `Jupyter`

## Limitations

Matching is still an analytical approximation because the two feeds do not expose a shared identifier for the same underlying price movement. Only identical observed transitions within the selected time window can be paired.

The original business result also covered a limited observation period and contained meaningful segment-level heterogeneity, so it should not be interpreted as causal proof that one platform is universally faster.

## Confidentiality

This public repository intentionally excludes:

- the original SQLite and DuckDB databases;
- proprietary price and heartbeat records;
- company, client and product names;
- internal repository and assignment names;
- internal URLs, infrastructure and local filesystem paths;
- credentials, tokens and configuration secrets;
- original screenshots and generated dbt/log metadata.

Only generalized findings, reusable analytical code and synthetic demo data are included.
