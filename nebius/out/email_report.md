FILE: scripts/email_report.py
```python
#!/usr/bin/env python3
import argparse
import base64
import io
import math
import os
import smtplib
import sys
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "processed"
DEFAULT_OUT = ROOT / "reports" / "weekly_email_report.html"

NAVY = "#1F2A44"
TEAL = "#1B9AAA"
LIGHT_GREY = "#F3F5F8"
RED = "#C0392B"
DISCLAIMER = "Educational summary based on historical data; not investment advice."
SMTP_VARIABLES = (
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "EMAIL_FROM",
    "EMAIL_TO",
)


def _clean_nav(nav_df: pd.DataFrame) -> pd.DataFrame:
    required = {"amfi_code", "date", "nav", "is_filled"}
    missing = required.difference(nav_df.columns)
    if missing:
        raise ValueError(f"NAV data is missing columns: {', '.join(sorted(missing))}")

    nav = nav_df.copy()
    nav["is_filled"] = pd.to_numeric(nav["is_filled"], errors="coerce")
    nav = nav.loc[nav["is_filled"].eq(0)].copy()
    nav["date"] = pd.to_datetime(nav["date"], errors="coerce")
    nav["nav"] = pd.to_numeric(nav["nav"], errors="coerce")
    nav["amfi_code"] = pd.to_numeric(nav["amfi_code"], errors="coerce")
    nav = nav.dropna(subset=["amfi_code", "date", "nav"])
    nav["amfi_code"] = nav["amfi_code"].astype("int64")
    return nav.sort_values(["amfi_code", "date"]).reset_index(drop=True)


def _calculate_movers(
    real_nav: pd.DataFrame, scorecard_df: pd.DataFrame, n_days: int
) -> tuple[pd.DataFrame, str, str]:
    if n_days < 2:
        raise ValueError("n_days must be at least 2")

    dates = list(real_nav["date"].drop_duplicates().sort_values())
    if len(dates) < n_days:
        raise ValueError(f"Need at least {n_days} trading days to compute weekly movers")

    week_dates = dates[-n_days:]
    start_date = pd.Timestamp(week_dates[0])
    end_date = pd.Timestamp(week_dates[-1])

    start_rows = (
        real_nav.loc[real_nav["date"].eq(start_date), ["amfi_code", "nav"]]
        .drop_duplicates("amfi_code", keep="last")
        .rename(columns={"nav": "nav_start"})
    )
    end_rows = (
        real_nav.loc[real_nav["date"].eq(end_date), ["amfi_code", "nav"]]
        .drop_duplicates("amfi_code", keep="last")
        .rename(columns={"nav": "nav_end"})
    )

    movers = start_rows.merge(end_rows, on="amfi_code", how="inner")
    movers = movers.loc[movers["nav_start"].gt(0)].copy()
    movers["weekly_return_pct"] = (
        movers["nav_end"] / movers["nav_start"] - 1
    ) * 100
    movers = movers.loc[np.isfinite(movers["weekly_return_pct"])].copy()

    metadata = scorecard_df[["amfi_code", "scheme_name", "category"]].copy()
    metadata["amfi_code"] = pd.to_numeric(metadata["amfi_code"], errors="coerce")
    metadata = metadata.dropna(subset=["amfi_code"])
    metadata["amfi_code"] = metadata["amfi_code"].astype("int64")
    metadata = metadata.drop_duplicates("amfi_code", keep="first")

    movers = movers.merge(metadata, on="amfi_code", how="left")
    missing_names = movers["scheme_name"].isna()
    movers.loc[missing_names, "scheme_name"] = (
        "AMFI " + movers.loc[missing_names, "amfi_code"].astype(str)
    )
    movers["category"] = movers["category"].fillna("Unknown")

    if movers.empty:
        raise ValueError("No schemes have NAV values at both weekly window endpoints")

    columns = [
        "amfi_code",
        "scheme_name",
        "category",
        "nav_start",
        "nav_end",
        "weekly_return_pct",
    ]
    return (
        movers[columns].reset_index(drop=True),
        start_date.strftime("%Y-%m-%d"),
        end_date.strftime("%Y-%m-%d"),
    )


def _split_movers(movers: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    top5 = (
        movers.sort_values(
            ["weekly_return_pct", "scheme_name"], ascending=[False, True]
        )
        .head(5)
        .reset_index(drop=True)
    )
    bottom5 = (
        movers.sort_values(
            ["weekly_return_pct", "scheme_name"], ascending=[True, True]
        )
        .head(5)
        .reset_index(drop=True)
    )
    return top5, bottom5


def compute_weekly_movers(
    nav_df: pd.DataFrame, scorecard_df: pd.DataFrame, n_days: int = 5
) -> tuple[pd.DataFrame, pd.DataFrame, str, str]:
    real_nav = _clean_nav(nav_df)
    movers, start_date, end_date = _calculate_movers(
        real_nav, scorecard_df, n_days
    )
    top5, bottom5 = _split_movers(movers)
    return top5, bottom5, start_date, end_date


def _fmt(value: object, digits: int = 2) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if not math.isfinite(number):
        return "N/A"
    return f"{number:.{digits}f}"


def _short_name(value: object, limit: int = 44) -> str:
    text = str(value)
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _make_chart(top5: pd.DataFrame, bottom5: pd.DataFrame) -> bytes:
    chart_rows = pd.concat([top5, bottom5], ignore_index=True)
    names = [_short_name(name) for name in chart_rows["scheme_name"]]
    values = chart_rows["weekly_return_pct"].astype(float).tolist()
    colors = [TEAL] * len(top5) + [RED] * len(bottom5)

    height = max(4.4, 1.8 + 0.43 * len(chart_rows))
    fig, ax = plt.subplots(figsize=(9, height), dpi=140)
    try:
        positions = list(range(len(chart_rows)))
        bars = ax.barh(positions, values, color=colors, height=0.66)
        ax.set_yticks(positions)
        ax.set_yticklabels(names, fontsize=8.5, color=NAVY)
        ax.invert_yaxis()
        ax.axvline(0, color="#7B8494", linewidth=0.8)
        ax.set_xlabel("Weekly NAV return (%)", fontsize=10, color=NAVY)
        ax.set_title(
            "Top-5 and Bottom-5 Weekly NAV Movers",
            fontsize=13,
            fontweight="bold",
            color=NAVY,
            pad=12,
        )
        ax.xaxis.grid(True, color="#DCE2E9", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.tick_params(axis="x", labelsize=8.5, colors=NAVY)
        ax.margins(x=0.20)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#DCE2E9")
        ax.bar_label(
            bars,
            labels=[f"{value:+.2f}%" for value in values],
            padding=4,
            fontsize=8,
            color=NAVY,
        )
        fig.tight_layout()

        buffer = io.BytesIO()
        fig.savefig(
            buffer, format="png", bbox_inches="tight", facecolor="white"
        )
        return buffer.getvalue()
    finally:
        plt.close(fig)


def _mover_rows(frame: pd.DataFrame, title: str) -> str:
    rows = [
        f'<tr><td colspan="3" style="padding:9px 10px;background:{LIGHT_GREY};'
        f'color:{NAVY};font-size:12px;font-weight:bold;">{escape(title)}</td></tr>'
    ]
    for row in frame.itertuples(index=False):
        value = float(row.weekly_return_pct)
        value_color = RED if value < 0 else TEAL
        rows.append(
            "<tr>"
            f'<td style="padding:10px;border-bottom:1px solid #E3E8EE;color:{NAVY};'
            f'font-size:12px;line-height:1.35;">{escape(str(row.scheme_name))}</td>'
            f'<td style="padding:10px;border-bottom:1px solid #E3E8EE;color:#526078;'
            f'font-size:12px;">{escape(str(row.category))}</td>'
            f'<td align="right" style="padding:10px;border-bottom:1px solid #E3E8EE;'
            f'color:{value_color};font-size:12px;font-weight:bold;white-space:nowrap;">'
            f"{value:+.2f}%</td></tr>"
        )
    return "".join(rows)


def _scorecard_rows(frame: pd.DataFrame) -> str:
    rows = []
    for _, row in frame.iterrows():
        rows.append(
            "<tr>"
            f'<td align="center" style="padding:10px 6px;border-bottom:1px solid '
            f'#E3E8EE;color:{NAVY};font-size:12px;">{_fmt(row["rank"], 0)}</td>'
            f'<td style="padding:10px 6px;border-bottom:1px solid #E3E8EE;color:'
            f'{NAVY};font-size:12px;line-height:1.35;">'
            f'{escape(str(row["scheme_name"]))}</td>'
            f'<td style="padding:10px 6px;border-bottom:1px solid #E3E8EE;color:'
            f'#526078;font-size:12px;">{escape(str(row["category"]))}</td>'
            f'<td align="right" style="padding:10px 6px;border-bottom:1px solid '
            f'#E3E8EE;color:{NAVY};font-size:12px;white-space:nowrap;">'
            f'{_fmt(row["cagr_3yr_pct"])}%</td>'
            f'<td align="right" style="padding:10px 6px;border-bottom:1px solid '
            f'#E3E8EE;color:{NAVY};font-size:12px;">{_fmt(row["sharpe"])}</td>'
            f'<td align="right" style="padding:10px 6px;border-bottom:1px solid '
            f'#E3E8EE;color:{TEAL};font-size:12px;font-weight:bold;">'
            f'{_fmt(row["score"])}</td></tr>'
        )
    return "".join(rows)


def _render_html(
    *,
    start_date: str,
    end_date: str,
    tracked_count: int,
    weekly_avg: float,
    leader: pd.Series,
    top5: pd.DataFrame,
    bottom5: pd.DataFrame,
    scorecard_top5: pd.DataFrame,
    risk_row: pd.Series,
    dataset_start: str,
    dataset_end: str,
    chart_src: str,
) -> str:
    leader_name = str(leader["scheme_name"])
    leader_short = leader_name.split(" - ")[0]
    if leader_short != leader_name:
        leader_short += "..."
    avg_color = RED if weekly_avg < 0 else TEAL
    risk_name = escape(str(risk_row["scheme_name"]))

    mover_rows = _mover_rows(top5, "Top 5 weekly movers")
    mover_rows += _mover_rows(bottom5, "Bottom 5 weekly movers")
    scorecard_rows = _scorecard_rows(scorecard_top5)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Bluestock Mutual Fund Weekly Summary</title>
<style>
@media only screen and (max-width:620px) {{
  .stack {{display:block!important;width:100%!important;box-sizing:border-box;
           border-right:0!important;border-bottom:2px solid #FFFFFF!important;}}
  .content-pad {{padding:16px!important;}}
}}
</style>
</head>
<body style="margin:0;padding:0;background:#E9EDF2;font-family:Arial,Helvetica,sans-serif;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
       style="width:100%;background:#E9EDF2;">
<tr><td align="center" style="padding:20px 8px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0"
       style="width:100%;max-width:600px;background:#FFFFFF;border-collapse:collapse;">
  <tr>
    <td style="padding:26px 24px;background:{NAVY};">
      <div style="color:#FFFFFF;font-size:23px;line-height:1.25;font-weight:bold;">
        Bluestock Mutual Fund Weekly Summary
      </div>
      <div style="padding-top:9px;color:#BFE8ED;font-size:13px;">
        Reporting week: {escape(start_date)} to {escape(end_date)}
      </div>
    </td>
  </tr>
  <tr>
    <td class="content-pad" style="padding:20px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="width:100%;border-collapse:separate;border-spacing:0;background:{LIGHT_GREY};">
        <tr>
          <td class="stack" width="33.33%" align="center"
              style="width:33.33%;padding:16px 8px;border-right:2px solid #FFFFFF;">
            <div style="color:#647087;font-size:11px;text-transform:uppercase;">
              Tracked Schemes
            </div>
            <div style="padding-top:7px;color:{NAVY};font-size:25px;font-weight:bold;">
              {tracked_count}
            </div>
          </td>
          <td class="stack" width="33.33%" align="center"
              style="width:33.33%;padding:16px 8px;border-right:2px solid #FFFFFF;">
            <div style="color:#647087;font-size:11px;text-transform:uppercase;">
              Weekly Avg Return
            </div>
            <div style="padding-top:7px;color:{avg_color};font-size:23px;font-weight:bold;">
              {weekly_avg:+.2f}%
            </div>
          </td>
          <td class="stack" width="33.33%" align="center"
              style="width:33.33%;padding:14px 10px;">
            <div style="color:#647087;font-size:11px;text-transform:uppercase;">
              Top Scorecard Fund
            </div>
            <div title="{escape(leader_name)}"
                 style="padding-top:7px;color:{NAVY};font-size:12px;line-height:1.35;font-weight:bold;">
              {escape(leader_short)}
            </div>
            <div style="padding-top:4px;color:{TEAL};font-size:12px;font-weight:bold;">
              Score {_fmt(leader["score"])}
            </div>
          </td>
        </tr>
      </table>
    </td>
  </tr>
  <tr>
    <td class="content-pad" style="padding:0 20px 20px;">
      <h2 style="margin:0 0 12px;color:{NAVY};font-size:17px;border-bottom:3px solid {TEAL};
                 padding-bottom:8px;">Top-5 &amp; Bottom-5 Weekly NAV Movers</h2>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="width:100%;border-collapse:collapse;">
        <tr style="background:{NAVY};">
          <th align="left" style="padding:10px;color:#FFFFFF;font-size:11px;">Fund</th>
          <th align="left" style="padding:10px;color:#FFFFFF;font-size:11px;">Category</th>
          <th align="right" style="padding:10px;color:#FFFFFF;font-size:11px;">Week</th>
        </tr>
        {mover_rows}
      </table>
      <div style="padding-top:7px;color:#6B7688;font-size:10px;">
        Return = (ending NAV / starting NAV - 1) × 100 over the reporting window.
      </div>
    </td>
  </tr>
  <tr>
    <td class="content-pad" style="padding:0 20px 22px;">
      <img src="{chart_src}" width="560" alt="Top and bottom weekly NAV movers chart"
           style="display:block;width:100%;max-width:560px;height:auto;border:0;">
    </td>
  </tr>
  <tr>
    <td class="content-pad" style="padding:0 20px 22px;">
      <h2 style="margin:0 0 12px;color:{NAVY};font-size:17px;border-bottom:3px solid {TEAL};
                 padding-bottom:8px;">Top 5 Scorecard Funds</h2>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="width:100%;border-collapse:collapse;">
        <tr style="background:{NAVY};">
          <th style="padding:9px 6px;color:#FFFFFF;font-size:10px;">Rank</th>
          <th align="left" style="padding:9px 6px;color:#FFFFFF;font-size:10px;">Fund</th>
          <th align="left" style="padding:9px 6px;color:#FFFFFF;font-size:10px;">Category</th>
          <th align="right" style="padding:9px 6px;color:#FFFFFF;font-size:10px;">3Y CAGR</th>
          <th align="right" style="padding:9px 6px;color:#FFFFFF;font-size:10px;">Sharpe</th>
          <th align="right" style="padding:9px 6px;color:#FFFFFF;font-size:10px;">Score</th>
        </tr>
        {scorecard_rows}
      </table>
    </td>
  </tr>
  <tr>
    <td class="content-pad" style="padding:0 20px 22px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="width:100%;background:#FDF0EE;border-left:5px solid {RED};">
        <tr><td style="padding:15px;">
          <div style="color:{RED};font-size:16px;font-weight:bold;">Risk Note</div>
          <div style="padding-top:7px;color:{NAVY};font-size:12px;line-height:1.5;">
            Largest 95% daily VaR loss: <strong>{risk_name}</strong><br>
            <strong style="color:{RED};">95% VaR: {_fmt(risk_row["var_95_pct"])}%</strong>
            &nbsp;&nbsp;
            <strong style="color:{RED};">95% CVaR: {_fmt(risk_row["cvar_95_pct"])}%</strong><br>
            Based on {_fmt(risk_row["n_days"], 0)} daily observations. CVaR estimates the
            average loss beyond the 95% VaR threshold.
          </div>
        </td></tr>
      </table>
    </td>
  </tr>
  <tr>
    <td style="padding:18px 20px;background:{LIGHT_GREY};color:#657084;font-size:10px;
               line-height:1.55;">
      <strong>{DISCLAIMER}</strong><br>
      Dataset caveat: observed trading-day NAV history covers {escape(dataset_start)} to
      {escape(dataset_end)}; filled rows are excluded. Scorecard and risk metrics use their
      precomputed historical windows, which may differ from this weekly reporting window.
    </td>
  </tr>
</table>
</td></tr>
</table>
</body>
</html>"""


def _render_plain_text(
    *,
    start_date: str,
    end_date: str,
    tracked_count: int,
    weekly_avg: float,
    leader: pd.Series,
    top5: pd.DataFrame,
    bottom5: pd.DataFrame,
    scorecard_top5: pd.DataFrame,
    risk_row: pd.Series,
    dataset_start: str,
    dataset_end: str,
) -> str:
    lines = [
        "Bluestock Mutual Fund Weekly Summary",
        f"Reporting week: {start_date} to {end_date}",
        "",
        f"Tracked schemes: {tracked_count}",
        f"Weekly average return: {weekly_avg:+.2f}%",
        f"Top scorecard fund: {leader['scheme_name']} "
        f"(Score {_fmt(leader['score'])})",
        "",
        "Top 5 weekly movers:",
    ]
    for row in top5.itertuples(index=False):
        lines.append(
            f"- {row.scheme_name} ({row.category}): "
            f"{float(row.weekly_return_pct):+.2f}%"
        )
    lines.extend(["", "Bottom 5 weekly movers:"])
    for row in bottom5.itertuples(index=False):
        lines.append(
            f"- {row.scheme_name} ({row.category}): "
            f"{float(row.weekly_return_pct):+.2f}%"
        )

    lines.extend(["", "Top 5 scorecard funds:"])
    for _, row in scorecard_top5.iterrows():
        lines.append(
            f"- #{_fmt(row['rank'], 0)} {row['scheme_name']} | "
            f"{row['category']} | 3Y CAGR {_fmt(row['cagr_3yr_pct'])}% | "
            f"Sharpe {_fmt(row['sharpe'])} | Score {_fmt(row['score'])}"
        )

    lines.extend(
        [
            "",
            "Risk Note:",
            f"{risk_row['scheme_name']} — 95% VaR: "
            f"{_fmt(risk_row['var_95_pct'])}%, 95% CVaR: "
            f"{_fmt(risk_row['cvar_95_pct'])}%.",
            "",
            DISCLAIMER,
            f"Dataset caveat: trading-day NAV history covers {dataset_start} to "
            f"{dataset_end}; scorecard and risk windows may differ.",
            "The weekly movers chart is embedded in the HTML version.",
        ]
    )
    return "\n".join(lines)


def build_email_report(out_path: Path | None = None) -> tuple[str, str, bytes]:
    destination = out_path if out_path is not None else DEFAULT_OUT
    nav_df = pd.read_csv(DATA_DIR / "02_nav_history.csv")
    scorecard_df = pd.read_csv(DATA_DIR / "fund_scorecard.csv")
    risk_df = pd.read_csv(DATA_DIR / "var_cvar_report.csv")

    if scorecard_df.empty or risk_df.empty:
        raise ValueError("Scorecard and risk reports must not be empty")

    real_nav = _clean_nav(nav_df)
    movers, start_date, end_date = _calculate_movers(real_nav, scorecard_df, 5)
    top5, bottom5 = _split_movers(movers)
    weekly_avg = float(movers["weekly_return_pct"].mean())

    ordered_scorecard = scorecard_df.sort_values(
        ["rank", "amfi_code"], na_position="last"
    )
    scorecard_top5 = ordered_scorecard.head(5).copy()
    leader = ordered_scorecard.iloc[0]
    tracked_count = int(scorecard_df["amfi_code"].nunique())

    risk_rank = pd.to_numeric(risk_df["var_rank"], errors="coerce")
    ranked_risk = risk_df.loc[risk_rank.eq(1)]
    if ranked_risk.empty:
        risk_row = risk_df.sort_values("var_95_pct").iloc[0]
    else:
        risk_row = ranked_risk.iloc[0]

    dataset_start = real_nav["date"].min().strftime("%Y-%m-%d")
    dataset_end = real_nav["date"].max().strftime("%Y-%m-%d")
    chart_png = _make_chart(top5, bottom5)
    chart_uri = "data:image/png;base64," + base64.b64encode(chart_png).decode("ascii")

    common = {
        "start_date": start_date,
        "end_date": end_date,
        "tracked_count": tracked_count,
        "weekly_avg": weekly_avg,
        "leader": leader,
        "top5": top5,
        "bottom5": bottom5,
        "scorecard_top5": scorecard_top5,
        "risk_row": risk_row,
        "dataset_start": dataset_start,
        "dataset_end": dataset_end,
    }
    html_str = _render_html(**common, chart_src=chart_uri)
    plain_text = _render_plain_text(**common)

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html_str, encoding="utf-8")
    return html_str, plain_text, chart_png


def validate_smtp_env(env: dict[str, str] | None = None) -> dict[str, str]:
    source = os.environ if env is None else env
    missing = []
    values = {}
    for name in SMTP_VARIABLES:
        value = source.get(name)
        if value is None or not str(value).strip():
            missing.append(name)
        else:
            values[name] = str(value).strip()

    if missing:
        raise ValueError(
            "Missing required environment variables for --send: "
            + ", ".join(missing)
        )
    if not [item.strip() for item in values["EMAIL_TO"].split(",") if item.strip()]:
        raise ValueError("EMAIL_TO must contain at least one recipient")
    return values


def _send_email(
    settings: dict[str, str],
    html_str: str,
    plain_text: str,
    chart_png: bytes,
) -> int:
    recipients = [
        item.strip() for item in settings["EMAIL_TO"].split(",") if item.strip()
    ]
    if not recipients:
        raise ValueError("EMAIL_TO must contain at least one recipient")

    chart_uri = "data:image/png;base64," + base64.b64encode(chart_png).decode("ascii")
    email_html = html_str.replace(chart_uri, "cid:weekly_movers_chart", 1)

    message = MIMEMultipart("related")
    message["Subject"] = "Bluestock Mutual Fund Weekly Summary"
    message["From"] = settings["EMAIL_FROM"]
    message["To"] = ", ".join(recipients)

    alternative = MIMEMultipart("alternative")
    message.attach(alternative)
    alternative.attach(MIMEText(plain_text, "plain", "utf-8"))
    alternative.attach(MIMEText(email_html, "html", "utf-8"))

    image = MIMEImage(chart_png, _subtype="png", name="weekly_movers_chart.png")
    image.add_header("Content-ID", "<weekly_movers_chart>")
    image.add_header(
        "Content-Disposition", "inline", filename="weekly_movers_chart.png"
    )
    message.attach(image)

    port = int(settings["SMTP_PORT"])
    with smtplib.SMTP(settings["SMTP_HOST"], port) as smtp:
        smtp.starttls()
        smtp.login(settings["SMTP_USER"], settings["SMTP_PASSWORD"])
        smtp.send_message(
            message,
            from_addr=settings["EMAIL_FROM"],
            to_addrs=recipients,
        )
    return len(recipients)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and optionally send the weekly mutual fund HTML report."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--preview", action="store_true", help="Build the standalone HTML preview"
    )
    mode.add_argument(
        "--send", action="store_true", help="Build the report and send it via SMTP"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help=f"Output HTML path (default: {DEFAULT_OUT})",
    )
    args = parser.parse_args(argv)

    settings = None
    if args.send:
        try:
            settings = validate_smtp_env()
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    out_path = args.out if args.out is not None else DEFAULT_OUT
    html_str, plain_text, chart_png = build_email_report(out_path)
    print(f"Report written to: {out_path.resolve()}")

    if args.send:
        try:
            recipient_count = _send_email(
                settings, html_str, plain_text, chart_png
            )
        except (OSError, ValueError, smtplib.SMTPException) as exc:
            print(f"Error sending email: {exc}", file=sys.stderr)
            return 1
        print(f"Email sent to {recipient_count} recipient(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```
Default and `--preview` perform no network access; `--send` validates all six environment variables before connecting. The preview uses a base64 chart, while SMTP uses the equivalent CID-embedded PNG.
