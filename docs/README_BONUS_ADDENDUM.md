## Bonus Features

Run the following commands from the repository root after installing the project dependencies and generating the processed datasets under `data/processed/`.

### Interactive Streamlit Dashboard

```bash
streamlit run dashboard/streamlit_app.py
```

The dashboard provides four sidebar-navigated pages: **Market Overview**, **Fund Performance**, **Investor Insights**, and **Risk & Recommender**. Each page includes interactive filters, and the final page exposes risk-profile and recommendation-count controls.

### Power BI Build Specification

The Power BI implementation guide is available at [`dashboard/POWERBI_SPEC.md`](dashboard/POWERBI_SPEC.md). It documents the report pages, data model, slicers, visuals, measures, and formatting needed to reproduce the dashboard in Power BI Desktop.

### Weekday NAV Refresh Scheduler

Run the scheduler directly, or force an immediate refresh followed by the ETL pipeline:

```bash
python scripts/scheduled_nav_refresh.py
python scripts/scheduled_nav_refresh.py --force --run-etl
```

Without `--force`, the scheduler skips Saturdays and Sundays. A refresh fetches only through the mocked/real ingestion boundary, appends previously unseen NAV dates, writes `live_nav_all.csv`, and records progress in the configured log file. `--run-etl` rebuilds downstream processed datasets after a successful refresh.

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
