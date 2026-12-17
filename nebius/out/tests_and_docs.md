FILE: tests/test_bonus.py
```python
from __future__ import annotations

import datetime
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import efficient_frontier  # noqa: E402
from scripts import email_report  # noqa: E402
from scripts import monte_carlo  # noqa: E402
from scripts import scheduled_nav_refresh  # noqa: E402


PAGES = (
    "Market Overview",
    "Fund Performance",
    "Investor Insights",
    "Risk & Recommender",
)


def _page_filter_widgets(at: AppTest) -> list:
    """Return standard Streamlit input widgets, excluding page navigation."""
    widgets = []
    for widget_type in (
        "multiselect",
        "slider",
        "radio",
        "selectbox",
        "date_input",
    ):
        widgets.extend(list(getattr(at, widget_type)))
    return [
        widget
        for widget in widgets
        if getattr(widget, "key", None) != "nav_page"
    ]


def _exercise_fund_performance_slicer(at: AppTest) -> None:
    multiselects = list(at.multiselect)
    assert multiselects, "Fund Performance must expose a multiselect slicer"

    widget = multiselects[0]
    current_value = widget.value
    selected = list(current_value) if current_value is not None else []

    if selected:
        # Removing a selection always uses values already known to be valid.
        widget.set_value(selected[:-1]).run()
    else:
        options = list(widget.options)
        assert options, "The Fund Performance multiselect has no options"
        widget.set_value([options[0]]).run()


def _exercise_recommender_controls(at: AppTest) -> None:
    risk_radios = [
        widget
        for widget in list(at.radio)
        if getattr(widget, "key", None) == "rec_risk"
    ]

    if risk_radios:
        risk_radio = risk_radios[0]
        options = list(risk_radio.options)
        assert options, "rec_risk must have at least one option"

        if "High" in options:
            new_value = "High"
        else:
            new_value = next(
                (option for option in options if option != risk_radio.value),
                None,
            )
        assert new_value is not None, "rec_risk could not be changed"
        risk_radio.set_value(new_value).run()
        return

    top_n_sliders = [
        widget
        for widget in list(at.slider)
        if getattr(widget, "key", None) == "rec_top_n"
    ]
    assert top_n_sliders, "Neither rec_risk nor rec_top_n was rendered"

    top_n = top_n_sliders[0]
    new_value = top_n.max if top_n.value != top_n.max else top_n.min
    assert new_value != top_n.value, "rec_top_n must permit a value change"
    top_n.set_value(new_value).run()


def test_streamlit_all_pages_and_slicers() -> None:
    app_path = ROOT / "dashboard" / "streamlit_app.py"
    assert app_path.is_file(), f"Dashboard not found: {app_path}"

    at = AppTest.from_file(str(app_path), default_timeout=60).run()
    assert not at.exception, f"Initial dashboard run failed: {at.exception}"

    for page in PAGES:
        at.sidebar.radio(key="nav_page").set_value(page).run()
        assert not at.exception, f"{page} raised an exception: {at.exception}"

        filters = _page_filter_widgets(at)
        assert len(filters) >= 2, (
            f"{page} rendered only {len(filters)} non-navigation filter widgets"
        )

        if page == "Fund Performance":
            _exercise_fund_performance_slicer(at)
            assert not at.exception, (
                "Changing a Fund Performance slicer raised an exception: "
                f"{at.exception}"
            )

        if page == "Risk & Recommender":
            _exercise_recommender_controls(at)
            assert not at.exception, (
                "Changing a recommender control raised an exception: "
                f"{at.exception}"
            )


def test_monte_carlo_shape_percentiles_and_reproducibility() -> None:
    returns = np.random.default_rng(0).normal(0.0004, 0.01, size=500)

    paths = monte_carlo.simulate_paths(
        returns,
        start_nav=100.0,
        years=2,
        n_paths=500,
        method="gbm",
        seed=42,
    )
    repeated = monte_carlo.simulate_paths(
        returns,
        start_nav=100.0,
        years=2,
        n_paths=500,
        method="gbm",
        seed=42,
    )

    expected_shape = (500, 2 * 252 + 1)
    assert paths.shape == expected_shape
    assert np.array_equal(paths, repeated)
    assert np.all(paths[:, 0] == 100.0)
    assert np.all(np.isfinite(paths))
    assert np.all(paths > 0.0)

    bands = monte_carlo.compute_percentile_bands(paths)
    assert set(bands) == {"p5", "p25", "p50", "p75", "p95"}
    for band in bands.values():
        assert isinstance(band, np.ndarray)
        assert band.shape == (expected_shape[1],)

    assert np.all(bands["p5"] <= bands["p25"])
    assert np.all(bands["p25"] <= bands["p50"])
    assert np.all(bands["p50"] <= bands["p75"])
    assert np.all(bands["p75"] <= bands["p95"])

    bootstrap_paths = monte_carlo.simulate_paths(
        returns,
        start_nav=100.0,
        years=2,
        n_paths=500,
        method="bootstrap",
        seed=42,
    )
    assert bootstrap_paths.shape == expected_shape
    assert np.all(np.isfinite(bootstrap_paths))
    assert np.all(bootstrap_paths > 0.0)


def test_efficient_frontier_constraints_and_sharpe() -> None:
    processed = ROOT / "data" / "processed"
    nav_history = pd.read_csv(processed / "02_nav_history.csv")
    master = pd.read_csv(processed / "01_fund_master.csv")
    scorecard = pd.read_csv(processed / "fund_scorecard.csv")

    codes = efficient_frontier.select_default_funds(scorecard, master)
    assert len(codes) == 5
    assert len(set(codes)) == 5

    observed = nav_history.loc[nav_history["is_filled"] == 0].copy()
    observed["date"] = pd.to_datetime(observed["date"])
    observed["nav"] = pd.to_numeric(observed["nav"], errors="raise")
    observed = observed.loc[observed["scheme_code"].isin(codes)]

    prices = observed.pivot_table(
        index="date",
        columns="scheme_code",
        values="nav",
        aggfunc="last",
    ).sort_index()
    prices = prices.reindex(columns=codes)

    returns = prices.pct_change(fill_method=None)
    returns = returns.replace([np.inf, -np.inf], np.nan).dropna(how="any")
    assert returns.shape[1] == 5
    assert len(returns) > 1, "Insufficient aligned return observations"

    result = efficient_frontier.optimize_portfolios(
        returns,
        n_frontier=20,
        n_random=500,
        seed=42,
    )

    for portfolio_name in ("min_var", "max_sharpe", "equal_weight"):
        portfolio = result[portfolio_name]
        weights = np.asarray(portfolio["weights"], dtype=float)

        assert weights.shape == (5,)
        assert np.all(np.isfinite(weights))
        assert abs(float(np.sum(weights)) - 1.0) < 1e-6
        assert np.all(weights >= -1e-9)

        for metric in ("return", "volatility", "sharpe"):
            assert metric in portfolio
            assert np.isfinite(float(portfolio[metric]))

    assert (
        result["max_sharpe"]["sharpe"]
        >= result["equal_weight"]["sharpe"] - 1e-6
    )


def test_email_report_html_and_send_refusal() -> None:
    with tempfile.TemporaryDirectory() as temporary_directory:
        tmp_html = Path(temporary_directory) / "weekly_report.html"

        subject, html_body, attachment = email_report.build_email_report(
            out_path=tmp_html
        )
        assert isinstance(subject, str)
        assert isinstance(html_body, str)
        assert isinstance(attachment, bytes)

        assert tmp_html.is_file()
        assert tmp_html.stat().st_size > 0
        html = tmp_html.read_text(encoding="utf-8")

        for required_text in ("Bluestock", "Risk", "Mirae Asset"):
            assert required_text in html
        assert "not investment advice" in html

        with patch.dict(os.environ, {}, clear=True):
            try:
                return_code = email_report.main(
                    ["--send", "--out", str(tmp_html)]
                )
            except ValueError:
                return_code = 1
            except SystemExit as exc:
                if isinstance(exc.code, int):
                    return_code = exc.code
                else:
                    return_code = 0 if exc.code is None else 1

        assert return_code != 0


def _sample_nav_frame(dates: tuple[str, ...]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "scheme_code": [119018] * len(dates),
            "date": list(dates),
            "nav": [100.0 + 0.25 * index for index in range(len(dates))],
            "is_filled": [0] * len(dates),
        }
    )


def test_scheduled_nav_refresh_weekday_guard_and_incremental_append() -> None:
    saturday = datetime.date(2026, 4, 18)
    sunday = datetime.date(2026, 4, 19)
    monday = datetime.date(2026, 4, 20)

    assert scheduled_nav_refresh.is_weekday(saturday) is False
    assert scheduled_nav_refresh.is_weekday(sunday) is False
    assert scheduled_nav_refresh.is_weekday(monday) is True

    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary_root = Path(temporary_directory)
        tmp_raw = temporary_root / "raw"
        tmp_raw.mkdir()
        tmp_log = temporary_root / "scheduled_nav_refresh.log"
        existing_path = tmp_raw / "nav_119018.csv"

        existing = _sample_nav_frame(("2026-04-15", "2026-04-16"))
        fetched = _sample_nav_frame(
            ("2026-04-16", "2026-04-17", "2026-04-20")
        )
        existing.to_csv(existing_path, index=False)

        combined, n_new = scheduled_nav_refresh.append_new_nav_rows(
            existing_path,
            fetched.copy(deep=True),
        )

        assert n_new == 2
        assert len(combined) == 4
        assert len(combined.drop_duplicates()) == 4

        combined_dates = pd.to_datetime(combined["date"]).dt.strftime(
            "%Y-%m-%d"
        )
        assert combined_dates.tolist() == [
            "2026-04-15",
            "2026-04-16",
            "2026-04-17",
            "2026-04-20",
        ]
        assert combined_dates.is_unique
        assert combined_dates.is_monotonic_increasing

        # A false weekday guard represents the mocked Saturday, 2026-04-18.
        with (
            patch.object(
                scheduled_nav_refresh,
                "is_weekday",
                return_value=False,
            ),
            patch.object(
                scheduled_nav_refresh,
                "fetch_scheme",
            ) as fetch_mock,
        ):
            weekend_rc = scheduled_nav_refresh.main(
                [
                    "--raw-dir",
                    str(tmp_raw),
                    "--log-file",
                    str(tmp_log),
                ]
            )

        assert weekend_rc == 0
        assert fetch_mock.call_count == 0
        assert not (tmp_raw / "live_nav_all.csv").exists()

        with patch.object(
            scheduled_nav_refresh,
            "fetch_scheme",
            side_effect=lambda *args, **kwargs: fetched.copy(deep=True),
        ) as fetch_mock:
            forced_rc = scheduled_nav_refresh.main(
                [
                    "--force",
                    "--raw-dir",
                    str(tmp_raw),
                    "--log-file",
                    str(tmp_log),
                ]
            )

        assert forced_rc == 0
        assert fetch_mock.call_count > 0

        live_path = tmp_raw / "live_nav_all.csv"
        assert live_path.is_file()
        live_nav = pd.read_csv(live_path)
        assert not live_nav.empty
        assert "date" in live_nav.columns
        assert live_nav["date"].nunique() == 4


def _run_all_tests() -> int:
    tests = (
        test_streamlit_all_pages_and_slicers,
        test_monte_carlo_shape_percentiles_and_reproducibility,
        test_efficient_frontier_constraints_and_sharpe,
        test_email_report_html_and_send_refusal,
        test_scheduled_nav_refresh_weekday_guard_and_incremental_append,
    )

    for test in tests:
        test()
        print(f"PASS: {test.__name__}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(_run_all_tests())
```

FILE: docs/README_BONUS_ADDENDUM.md
````markdown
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
````
