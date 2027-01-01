# Bluestock Mutual Fund Analytics

Bluestock Mutual Fund Analytics is an end-to-end data engineering and quantitative analytics project covering 40 Indian mutual fund schemes (34 equity and 6 debt). It automates raw data ingestion, quality profiling, cleaning, SQLite star-schema warehousing, risk/return metric computation (CAGR, Sharpe, Sortino, CAPM Alpha/Beta, VaR/CVaR, composite scorecard), investor behavior analysis, and a risk-appetite-based fund recommender CLI.

> **Data authenticity.** The project brief (Note on Data Authenticity, p. 21) states: "NAV values are anchored to real historical values and simulated forward using realistic return/volatility parameters consistent with actual market behaviour. Investor transaction data is synthetically generated but uses real geographic, demographic, and behavioural distributions observed in the Indian MF market." NAV-based and investor findings therefore describe this dataset, not live markets or real investors. Fund rankings and recommendations demonstrate the method and are **not investment advice**.

## Team

- Ratnesh Singh

## Tech Stack

- **Language:** Python 3.13
- **Data & Analytics:** pandas, NumPy, SciPy
- **Database:** SQLite (`bluestock_mf.db`), SQLAlchemy
- **Visualization & Notebooks:** Matplotlib, Seaborn, Plotly, Jupyter
- **Dashboard:** Power BI Desktop, Streamlit
- **Report & Slides:** ReportLab (PDF), python-pptx (PowerPoint)
- **Testing:** pytest
- **Live Data Ingestion:** `requests` (`api.mfapi.in`)

## Folder Structure

```text
mf-analytics/
├── data/
│   ├── raw/                     # 10 source CSVs (01_..10_) + live AMFI nav_*.csv & live_nav_all.csv
│   ├── processed/               # Cleaned CSVs + computed metrics (fund_scorecard, alpha_beta, var_cvar_report, ...)
│   └── db/                      # SQLite database (bluestock_mf.db, git-ignored; rebuilt by ETL)
├── notebooks/
│   ├── 01..05_*.ipynb           # Executed analysis notebooks
│   ├── Advanced_Analytics.ipynb # Condensed advanced-analytics notebook (see Notebooks below)
│   └── src/                     # Percent-format source scripts for notebooks 01-05
├── scripts/
│   ├── etl_pipeline.py          # End-to-end ETL orchestrator CLI
│   ├── data_ingestion.py        # Raw data quality profiling & AMFI cross-check
│   ├── clean_data.py            # Data cleaning & calendar forward-fill
│   ├── load_db.py               # SQLite star-schema loader & integrity checks
│   ├── compute_metrics.py       # Risk/return metrics & composite fund scorecard
│   ├── live_nav_fetch.py        # Live AMFI NAV fetcher (api.mfapi.in)
│   ├── scheduled_nav_refresh.py # Weekday incremental NAV refresh
│   ├── schedule/                # Cron definition and Windows Task Scheduler script
│   ├── recommender.py           # Risk-appetite mutual fund recommender CLI
│   ├── monte_carlo.py           # Monte Carlo NAV simulation
│   ├── efficient_frontier.py    # Markowitz efficient frontier
│   ├── email_report.py          # Weekly HTML email report
│   ├── build_report.py          # Builds Final_Report.pdf and Presentation.pptx
│   ├── report_analytics.py      # Extra aggregations used by the report
│   ├── report_layout.py         # PDF and slide layout helpers
│   └── asi_materialize.py       # Fills narrative prompt templates and validates their numbers
├── sql/
│   ├── schema.sql               # Star-schema DDL (dim_fund, dim_date, fact_* tables)
│   └── queries.sql              # Analytical SQL queries
├── dashboard/
│   ├── bluestock_mf_dashboard.pbix # Power BI dashboard
│   ├── Dashboard.pdf            # PDF export of the dashboard
│   ├── page1..4_*.png           # Page screenshots used in the report and slides
│   ├── build_pbip.py            # Generates the Power BI project in pbip/
│   ├── pbip/                    # Generated Power BI project (not meant to be committed)
│   ├── bluestock_theme.json     # Report colour theme
│   ├── POWERBI_SPEC.md          # Power BI build guide
│   └── streamlit_app.py         # Interactive Streamlit dashboard
├── tests/
│   └── test_bonus.py            # Tests for the bonus features
├── docs/
│   └── README_BONUS_ADDENDUM.md # Notes on the bonus features
├── nebius/                      # Code-generation prompts and outputs
├── asi/                         # Narrative prompt templates, filled prompts and section text
├── reports/
│   ├── Final_Report.pdf         # Final report
│   ├── Presentation.pptx        # Slide deck
│   ├── charts/                  # Chart images used by the report and slides
│   ├── facts/                   # Per-section figures computed from the CSVs
│   └── *.md, *.png, *.html      # Quality and cleaning logs, data dictionary, analysis outputs
├── logs/                        # Pipeline execution logs (etl.log)
├── requirements.txt
└── README.md
```

## Setup

Create and activate a virtual environment, then install dependencies:

```bash
python -m venv venv
```

**Windows (PowerShell):**

```powershell
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
source venv/bin/activate
```

**Install dependencies:**

```bash
pip install -r requirements.txt
```

## How to Run

### 1. Run the Full ETL Pipeline

Runs raw file checks, data quality profiling, cleaning, SQLite loading with row-count verification, and metric computation:

```bash
python scripts/etl_pipeline.py
```

Available flags:
- `--live`: Include the optional live NAV fetch step (`scripts/live_nav_fetch.py`). Network failures log a warning and allow the pipeline to continue.
- `--steps`: Comma-separated subset of steps to run (`check,live,quality,clean,load,metrics`).
- `--quiet`: Suppress stdout from called scripts while keeping logger output on console and in `logs/etl.log`.

Example with live NAV refresh:

```bash
python scripts/etl_pipeline.py --live
```

### 2. Recompute Risk Metrics & Scorecard Standalone

```bash
python scripts/compute_metrics.py
```

### 3. Run the Fund Recommender CLI

```bash
python scripts/recommender.py --risk Moderate
```

### 4. Build the Report and Slides

```bash
python scripts/build_report.py --dump-facts   # writes reports/facts/*.json (all figures computed from the CSVs)
python scripts/asi_materialize.py             # fills the prompt templates in asi/templates with those facts
# run the ASI model over asi/in/*.md -> asi/out/*.md (narrative text per section)
python scripts/asi_materialize.py --validate  # checks every number in the narrative against the facts
python scripts/build_report.py                # renders reports/Final_Report.pdf and reports/Presentation.pptx
```

The narrative text was generated by a language model from the facts files and then edited with AI assistance (see [Use of AI tools](#use-of-ai-tools)). Provenance and external assumptions (live mfapi.in pull, 6.5% risk-free rate, benchmark mapping, etc.) are listed in Section 2 of the report. If `asi/out/narr_*.md` is missing, the build falls back to deterministic text.

### 5. Notebooks & Database

- Open the notebooks in `notebooks/` in numerical order (`01` through `05`) using Jupyter. Notebooks can also be rebuilt from the `# %%` source scripts in `notebooks/src/`.
- `notebooks/Advanced_Analytics.ipynb` is a condensed companion to `05_advanced_analytics.ipynb`. It covers the same topics but plots rolling Sharpe for five large-cap funds rather than the five top-ranked ones, and writes `reports/var_cvar_report.csv` (returns as fractions) and `reports/rolling_sharpe_chart.png`. Notebook `05` also writes that chart, so the file reflects whichever notebook ran last; the report draws its own chart.
- The SQLite database (`data/db/bluestock_mf.db`) is git-ignored; rebuild it anytime by running `python scripts/etl_pipeline.py` (or `python scripts/load_db.py`).
- The star-schema definition is in `sql/schema.sql` and analytical queries are in `sql/queries.sql`.

## Power BI Dashboard

Open `dashboard/bluestock_mf_dashboard.pbix` in Power BI Desktop. It has four pages (**Industry Overview**, **Fund Performance**, **Investor Analytics**, **SIP & Market Trends**), each with slicers, and a **NAV Detail** drill-through page reached by right-clicking a scheme on Fund Performance. `dashboard/Dashboard.pdf` and `dashboard/page1..4_*.png` are exports for viewing without Power BI.

**On another machine:** the model reads CSV files from an absolute folder held in the `DataFolder` parameter. Change it under **Home > Transform data > Edit parameters** to this repository's `data\processed\` folder (keep the trailing backslash), then select **Refresh**.

[`dashboard/POWERBI_SPEC.md`](dashboard/POWERBI_SPEC.md) documents the data model, visuals and measures.

## Data Notes & Limitations

- **NAV History Window:** Covers `2022-01-03` to `2026-05-29` (~4.4 years), so 5-year CAGR is not computable from the NAV series and is omitted from `compute_metrics.py` outputs.
- **Transactions Window:** Investor transactions span `2024-01` to `2025-05`.
- **AUM & Category Inflows:** `03_aum_by_fund_house.csv` contains 9 AUM snapshots for 10 tracked fund houses only (latest, 2025-12-31: 62.74 lakh crore INR, 1,522 schemes, SBI Mutual Fund 19.92%). The project brief's industry-wide figures for December 2025 are 81 lakh crore INR across 1,908 schemes; `05_category_inflows.csv` covers 12 months.
- **Index returns:** Index levels and returns are those in the supplied dataset.
- **Benchmark Behavior:** Fund NAVs in this dataset behave unlike the benchmark indices (near-zero beta), so computed alpha, beta, and R-squared describe this dataset specifically.
- **AMFI Code Mapping:** `01_fund_master.csv` scheme codes differ from live AMFI codes; live NAV funds fetched via `scripts/live_nav_fetch.py` are matched by scheme name.
- **SIP Cadence:** Recorded SIP transaction dates are not strictly monthly (median gap is approximately 65 days).

## Use of AI tools

AI language-model tools generated parts of the code in this project, including the dashboard app, Monte Carlo simulation, efficient frontier, email report, scheduler, tests and report narrative (prompts and outputs are in the `nebius/` and `asi/` folders). AI tools were also used for the later fixes, the Power BI dashboard generator and export, report and slide editing, and review. The narrative text was generated from computed facts and then edited with AI assistance.

## Deliverables

| Rubric Item | Description | Artifact / Status |
| :--- | :--- | :--- |
| D1 | ETL pipeline | `scripts/etl_pipeline.py` (uses `data_ingestion.py`, `clean_data.py`, `load_db.py`, `compute_metrics.py`) |
| D2 | SQLite database | `sql/schema.sql`, `sql/queries.sql`; `data/db/bluestock_mf.db` is git-ignored, rebuild with the ETL |
| D3 | EDA notebook | `notebooks/03_eda_analysis.ipynb`, charts in `reports/charts/` |
| D4 | Performance metrics notebook + CSVs | `notebooks/04_performance_analytics.ipynb`, `data/processed/fund_scorecard.csv`, `alpha_beta.csv`, `tracking_error.csv`, `scripts/compute_metrics.py` |
| D5 | Interactive dashboard | `dashboard/bluestock_mf_dashboard.pbix` (Power BI, 4 pages plus NAV drill-through), `dashboard/Dashboard.pdf`, 4 page PNGs; see [Power BI Dashboard](#power-bi-dashboard). `dashboard/streamlit_app.py` is a Streamlit alternative |
| D6 | Advanced analytics notebook | `notebooks/05_advanced_analytics.ipynb`, `data/processed/var_cvar_report.csv`, `scripts/recommender.py` |
| D7 | Final report + slides | `reports/Final_Report.pdf`, `reports/Presentation.pptx` (built by `scripts/build_report.py`) |
| Supporting | Ingestion and cleaning notebooks, quality logs | `notebooks/01_data_ingestion.ipynb`, `notebooks/02_data_cleaning.ipynb`, `reports/data_quality_summary.md`, `reports/cleaning_log.md`, `reports/data_dictionary.md` |

## Bonus features

Run the following commands from the repository root after installing the project dependencies and generating the processed datasets under `data/processed/`.

### Interactive Streamlit Dashboard

```bash
streamlit run dashboard/streamlit_app.py
```

The dashboard provides four sidebar-navigated pages: **Market Overview**, **Fund Performance**, **Investor Insights**, and **Risk & Recommender**. Each page includes interactive filters, and the final page exposes risk-profile and recommendation-count controls.

### Weekday NAV Refresh Scheduler

Run the scheduler directly, or force an immediate refresh followed by the ETL pipeline:

```bash
python scripts/scheduled_nav_refresh.py
python scripts/scheduled_nav_refresh.py --force --run-etl
```

Without `--force`, the scheduler skips Saturdays and Sundays. A refresh downloads NAVs from `api.mfapi.in` using the fetch function in `scripts/live_nav_fetch.py` (the tests substitute a stub, so they need no network), appends previously unseen NAV dates, writes `live_nav_all.csv`, and records progress in the configured log file. `--run-etl` rebuilds downstream processed datasets after a successful refresh.

For Linux or macOS, review and install the supplied cron definition:

```bash
cat scripts/schedule/crontab.txt
crontab scripts/schedule/crontab.txt
crontab -l
```

For Windows Task Scheduler, run the supplied registration script from PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/schedule/register_windows_task.ps1
```

### Monte Carlo NAV Simulation

```bash
python scripts/monte_carlo.py --method gbm --paths 10000 --years 5
```

This simulates 10,000 five-year NAV paths using geometric Brownian motion calibrated from historical daily log returns and reports percentile fan-chart bands. Use `--method bootstrap` instead of `--method gbm` for historical-return bootstrap simulation.

### Markowitz Efficient Frontier

```bash
python scripts/efficient_frontier.py
```

The frontier workflow selects the default five-fund universe, computes aligned daily returns, and produces long-only minimum-variance, maximum-Sharpe, and equal-weight portfolios alongside the efficient-frontier outputs. The default annual risk-free rate is 6.5%.

### Automated Weekly HTML Email Report

Build the self-contained weekly report without sending email:

```bash
python scripts/email_report.py
```

Send it after configuring the SMTP and recipient environment variables required by `validate_smtp_env`:

```bash
python scripts/email_report.py --send
```

The report includes portfolio and fund highlights, risk information, and the investment-advice disclaimer. `--send` validates configuration before attempting an SMTP connection and exits unsuccessfully when required variables are missing.

### Bonus Test Suite

Run all five bonus tests through pytest:

```bash
python -m pytest -q tests/test_bonus.py
```

Or use the dependency-light direct runner, which prints `PASS: <test name>` after each successful test:

```bash
python tests/test_bonus.py
```

The suite exercises every dashboard page, Monte Carlo reproducibility and percentile ordering, portfolio constraints, HTML report generation, SMTP refusal without credentials, weekend scheduler behavior, and incremental NAV appending. External NAV retrieval is mocked, and sending without environment credentials never opens an SMTP connection.
