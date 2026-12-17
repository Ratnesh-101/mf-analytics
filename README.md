# Bluestock Mutual Fund Analytics

Bluestock Mutual Fund Analytics is an end-to-end data engineering and quantitative analytics project covering 40 Indian mutual fund schemes (34 equity and 6 debt). It automates raw data ingestion, quality profiling, cleaning, SQLite star-schema warehousing, risk/return metric computation (CAGR, Sharpe, Sortino, CAPM Alpha/Beta, VaR/CVaR, composite scorecard), investor behavior analysis, and a risk-appetite-based fund recommender CLI.

## Team

- Ratnesh Singh
- Berelli Priyanka
- Uttkarsh Raj

## Tech Stack

- **Language:** Python 3.13
- **Data & Analytics:** pandas, NumPy, SciPy
- **Database:** SQLite (`bluestock_mf.db`), SQLAlchemy
- **Visualization & Notebooks:** Matplotlib, Seaborn, Plotly, Jupyter
- **Live Data Ingestion:** `requests` (`api.mfapi.in`)

## Folder Structure

```text
mf-analytics/
├── data/
│   ├── raw/                 # 10 source CSVs (01_..10_) + live AMFI nav_*.csv & live_nav_all.csv
│   ├── processed/           # Cleaned CSVs + computed metrics (fund_metrics, fund_scorecard, alpha_beta, var_cvar_report)
│   └── db/                  # SQLite database (bluestock_mf.db, git-ignored; rebuilt by ETL)
├── notebooks/
│   ├── 01..05               # Executed analysis notebooks (01-05)
│   └── src/                 # Percent-format notebook source scripts (.py)
├── scripts/
│   ├── etl_pipeline.py      # End-to-end ETL orchestrator CLI
│   ├── data_ingestion.py    # Raw data quality profiling & AMFI cross-check
│   ├── clean_data.py        # Data cleaning & calendar forward-fill
│   ├── load_db.py           # SQLite star-schema loader & integrity checks
│   ├── compute_metrics.py   # Risk/return metrics & composite fund scorecard
│   ├── live_nav_fetch.py    # Live AMFI NAV fetcher (api.mfapi.in)
│   └── recommender.py       # Risk-appetite mutual fund recommender CLI
├── sql/
│   ├── schema.sql           # Star-schema DDL (dim_fund, dim_date, fact_* tables)
│   └── queries.sql          # Analytical SQL queries
├── dashboard/               # BI dashboard assets
├── reports/                 # Generated quality & cleaning reports (data_quality_summary.md, cleaning_log.md)
├── logs/                    # Pipeline execution logs (etl.log)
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

The narrative text is written by an LLM from the facts files only. Provenance and external assumptions (live mfapi.in pull, 6.5% risk-free rate, benchmark mapping, etc.) are listed in Section 2 of the report. If `asi/out/narr_*.md` is missing, the build falls back to deterministic text.

### 5. Notebooks & Database

- Open the notebooks in `notebooks/` in numerical order (`01` through `05`) using Jupyter. Notebooks can also be rebuilt from the `# %%` source scripts in `notebooks/src/`.
- The SQLite database (`data/db/bluestock_mf.db`) is git-ignored; rebuild it anytime by running `python scripts/etl_pipeline.py` (or `python scripts/load_db.py`).
- The star-schema definition is in `sql/schema.sql` and analytical queries are in `sql/queries.sql`.

## Data Notes & Limitations

- **NAV History Window:** Covers `2022-01-03` to `2026-05-29` (~4.4 years), so 5-year CAGR is not computable from the NAV series and is omitted from `compute_metrics.py` outputs.
- **Transactions Window:** Investor transactions span `2024-01` to `2025-05`.
- **AUM & Category Inflows:** `03_aum_by_fund_house.csv` contains 9 AUM snapshots; `05_category_inflows.csv` covers 12 months.
- **Benchmark Behavior:** Fund NAVs in this dataset behave unlike the benchmark indices (near-zero beta), so computed alpha, beta, and R-squared describe this dataset specifically.
- **AMFI Code Mapping:** `01_fund_master.csv` scheme codes differ from live AMFI codes; live NAV funds fetched via `scripts/live_nav_fetch.py` are matched by scheme name.
- **SIP Cadence:** Recorded SIP transaction dates are not strictly monthly (median gap is approximately 65 days).

## Deliverables

| Rubric Item | Description | Artifact / Status |
| :--- | :--- | :--- |
| D1 | ETL pipeline | `scripts/etl_pipeline.py` (uses `data_ingestion.py`, `clean_data.py`, `load_db.py`, `compute_metrics.py`) |
| D2 | SQLite database | `sql/schema.sql`, `sql/queries.sql`; `data/db/bluestock_mf.db` is git-ignored, rebuild with the ETL |
| D3 | EDA notebook | `notebooks/03_eda_analysis.ipynb`, charts in `reports/charts/` |
| D4 | Performance metrics notebook + CSVs | `notebooks/04_performance_analytics.ipynb`, `data/processed/fund_scorecard.csv`, `alpha_beta.csv`, `tracking_error.csv`, `scripts/compute_metrics.py` |
| D5 | Interactive dashboard | Not built yet (`dashboard/`) |
| D6 | Advanced analytics notebook | `notebooks/05_advanced_analytics.ipynb`, `data/processed/var_cvar_report.csv`, `scripts/recommender.py` |
| D7 | Final report + slides | `reports/Final_Report.pdf`, `reports/Presentation.pptx` (built by `scripts/build_report.py`) |
| Supporting | Ingestion and cleaning notebooks, quality logs | `notebooks/01_data_ingestion.ipynb`, `notebooks/02_data_cleaning.ipynb`, `reports/data_quality_summary.md`, `reports/cleaning_log.md`, `reports/data_dictionary.md` |
