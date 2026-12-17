from pathlib import Path
import sys

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "processed"
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from recommender import recommend

NAVY = "#1F2A44"
TEAL = "#1B9AAA"
LIGHT = "#F3F5F8"
RED = "#C0392B"
ORANGE = "#D9822B"
PALETTE = [TEAL, NAVY, ORANGE, RED, "#6C7A96", "#67B7A5", "#8E6C8A"]
RF = 0.065
TRADING_DAYS = 252
AGE_GROUPS = ["18-25", "26-35", "36-45", "46-55", "56+"]
RISK_GRADES = ["Low", "Moderate", "Moderately High", "High", "Very High"]
BENCHMARKS = ["NIFTY50", "NIFTY100"]


@st.cache_data(show_spinner=False)
def load_data():
    def read(name):
        return pd.read_csv(DATA_DIR / name, low_memory=False)

    master = read("01_fund_master.csv")
    nav_raw = read("02_nav_history.csv")
    aum = read("03_aum_by_fund_house.csv")
    sip = read("04_monthly_sip_inflows.csv")
    category_inflows = read("05_category_inflows.csv")
    folios = read("06_industry_folio_count.csv")
    performance = read("07_scheme_performance.csv")
    transactions = read("08_investor_transactions.csv")
    benchmarks = read("10_benchmark_indices.csv")
    scorecard = read("fund_scorecard.csv")
    var_report = read("var_cvar_report.csv")
    hhi = read("sector_hhi.csv")
    continuity = read("sip_continuity.csv")

    for frame, column in [
        (aum, "date"),
        (sip, "month"),
        (category_inflows, "month"),
        (folios, "month"),
        (transactions, "transaction_date"),
        (benchmarks, "date"),
    ]:
        frame[column] = pd.to_datetime(frame[column], errors="coerce")

    nav_raw["date"] = pd.to_datetime(nav_raw["date"], errors="coerce")
    observed_nav = nav_raw.loc[
        nav_raw["is_filled"].eq(0) & nav_raw["date"].notna() & nav_raw["nav"].notna()
    ]
    nav_panel = observed_nav.pivot(
        index="date", columns="amfi_code", values="nav"
    ).sort_index()

    return {
        "master": master,
        "nav": nav_panel,
        "aum": aum,
        "sip": sip,
        "category_inflows": category_inflows,
        "folios": folios,
        "performance": performance,
        "transactions": transactions,
        "benchmarks": benchmarks,
        "scorecard": scorecard,
        "var": var_report,
        "hhi": hhi,
        "continuity": continuity,
    }


@st.cache_data(show_spinner=False)
def cached_recommendation(risk_appetite, top_n):
    return recommend(risk_appetite, top_n)


def inject_css():
    st.markdown(
        f"""
        <style>
        :root {{color-scheme: light;}}
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{background: #FFFFFF; color: {NAVY};}}
        .stApp p, .stApp label, .stApp li, .stApp span, .stApp div[data-testid="stMarkdownContainer"] {{color: {NAVY};}}
        .block-container {{padding-top: 1.5rem; padding-bottom: 2rem;}}
        h1, h2, h3, h4 {{color: {NAVY} !important;}}
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div {{background: {LIGHT};}}
        [data-testid="stSidebar"] * {{color: {NAVY};}}
        [data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="popover"] li {{background-color: #FFFFFF !important; color: {NAVY} !important;}}
        [data-baseweb="tag"] {{background-color: {TEAL} !important;}}
        [data-baseweb="tag"] * {{color: #FFFFFF !important;}}
        [data-testid="stDataFrame"] {{background: #FFFFFF;}}
        [data-testid="stMetric"] {{
            background: {LIGHT};
            border: 1px solid #E0E6ED;
            border-top: 4px solid {TEAL};
            border-radius: 10px;
            padding: 14px 16px;
        }}
        [data-testid="stMetricLabel"] {{color: {NAVY}; font-weight: 600;}}
        [data-testid="stMetricValue"] {{color: {NAVY};}}
        .stCaptionContainer {{color: #58677D;}}
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_figure(fig, title, x_title=None, y_title=None, height=430):
    fig.update_layout(
        title={"text": title, "font": {"size": 20, "color": NAVY}},
        template="plotly_white",
        colorway=PALETTE,
        font={"color": NAVY},
        paper_bgcolor="white",
        plot_bgcolor="white",
        height=height,
        margin={"l": 20, "r": 25, "t": 60, "b": 40},
        legend={"orientation": "h", "yanchor": "top", "y": -0.22, "x": 0, "font": {"size": 11}},
    )
    fig.update_xaxes(title_text=x_title, showgrid=False, zeroline=False)
    fig.update_yaxes(
        title_text=y_title,
        gridcolor="#E5EAF0",
        zeroline=False,
        automargin=True,
    )
    return fig


def show_chart(fig):
    st.plotly_chart(
        fig,
        width="stretch",
        theme=None,
        config={"displayModeBar": False, "responsive": True},
    )


def shorten(value, limit=46):
    value = str(value)
    return value if len(value) <= limit else value[: limit - 1] + "…"


def normalize_date_range(value, lower, upper):
    start, end = lower, upper
    if isinstance(value, (tuple, list)):
        valid = [item for item in value if item is not None]
        if len(valid) >= 2:
            start, end = valid[0], valid[1]
        elif len(valid) == 1:
            start = end = valid[0]
    elif value is not None:
        start = end = value

    start, end = pd.Timestamp(start), pd.Timestamp(end)
    if start > end:
        start, end = end, start
    start = min(max(start, lower), upper)
    end = min(max(end, lower), upper)
    return start, end


def dynamic_picker(label, options, defaults, key):
    options = list(dict.fromkeys(options))
    if key not in st.session_state:
        st.session_state[key] = [
            item for item in dict.fromkeys(defaults) if item in options
        ]
    else:
        current = st.session_state.get(key, [])
        if not isinstance(current, list):
            current = []
        st.session_state[key] = [item for item in current if item in options]
    return st.multiselect(label, options, key=key)


def class_map(data):
    return data["master"].drop_duplicates("amfi_code").set_index("amfi_code")["category"]


def scorecard_view(data):
    score = data["scorecard"].copy()
    score["asset_class"] = score["amfi_code"].map(class_map(data))
    score["asset_class"] = score["asset_class"].fillna(score["category"])
    risk = data["performance"][["amfi_code", "risk_grade"]].drop_duplicates("amfi_code")
    return score.merge(risk, on="amfi_code", how="left")


def fund_label(code, names):
    return f"{shorten(names.get(code, code), 48)} · {code}"


def rebased(series):
    series = series.dropna()
    if series.empty or series.iloc[0] == 0:
        return None
    return series / series.iloc[0] * 100


def footer():
    st.divider()
    st.caption(
        "Data caveats: NAV window 2022-01-03 to 2026-05-29 "
        "(~4.4 years; 5-year CAGR omitted). Transactions window: 2024-01 to 2025-05."
    )
    st.caption(
        'Benchmark note: "fund NAVs show near-zero beta to the indices". '
        "Historical analytics are educational and do not guarantee future results."
    )


def render_market_overview(data):
    st.title("Market Overview")
    st.caption("Industry AUM, SIP flows, folios and category-level investment trends.")
    st.sidebar.header("Market filters")

    aum, sip = data["aum"], data["sip"]
    folios, inflows = data["folios"], data["category_inflows"]
    years = pd.concat(
        [aum["date"], sip["month"], folios["month"], inflows["month"]],
        ignore_index=True,
    ).dt.year.dropna().astype(int)
    year_min, year_max = int(years.min()), int(years.max())

    if year_min == year_max:
        year_range = (year_min, year_max)
        st.sidebar.caption(f"Available year: {year_min}")
    else:
        year_range = st.sidebar.slider(
            "Year range",
            year_min,
            year_max,
            (year_min, year_max),
            key="market_years",
        )

    houses = sorted(aum["fund_house"].dropna().unique())
    categories = sorted(inflows["category"].dropna().unique())
    selected_houses = st.sidebar.multiselect(
        "Fund houses", houses, default=houses, key="market_houses"
    )
    selected_categories = st.sidebar.multiselect(
        "Inflow categories", categories, default=categories, key="market_categories"
    )

    def in_years(frame, column):
        return frame.loc[
            frame[column].dt.year.between(year_range[0], year_range[1])
        ].copy()

    aum_years = in_years(aum, "date")
    sip_view = in_years(sip, "month").sort_values("month")
    folio_view = in_years(folios, "month").sort_values("month")
    inflow_years = in_years(inflows, "month")

    sbi_share, sbi_detail = None, "No AUM snapshot in selected years"
    if not aum_years.empty:
        latest = aum_years["date"].max()
        snapshot = aum_years.loc[aum_years["date"].eq(latest)]
        denominator = snapshot["aum_crore"].sum()
        sbi_aum = snapshot.loc[
            snapshot["fund_house"].eq("SBI Mutual Fund"), "aum_crore"
        ].sum()
        if denominator > 0:
            sbi_share = sbi_aum / denominator * 100
            sbi_detail = f"Industry share at {latest:%Y-%m-%d}; all houses in denominator"

    valid_sip = sip_view.dropna(subset=["sip_inflow_crore"])
    ath_value, ath_detail = None, "No SIP observations in selected years"
    if not valid_sip.empty:
        ath_row = valid_sip.loc[valid_sip["sip_inflow_crore"].idxmax()]
        ath_value = ath_row["sip_inflow_crore"]
        ath_detail = f"Recorded in {ath_row['month']:%b %Y}"

    folio_multiple, folio_detail = None, "No folio observations in selected years"
    valid_folios = folio_view.dropna(subset=["total_folios_crore"])
    if not valid_folios.empty:
        first, last = valid_folios.iloc[0], valid_folios.iloc[-1]
        if first["total_folios_crore"] > 0:
            folio_multiple = last["total_folios_crore"] / first["total_folios_crore"]
            folio_detail = (
                f"{first['total_folios_crore']:.2f} → "
                f"{last['total_folios_crore']:.2f} crore folios"
            )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "SBI Mutual Fund AUM share",
            f"{sbi_share:.2f}%" if sbi_share is not None else "N/A",
        )
        st.caption(sbi_detail)
    with col2:
        st.metric(
            "SIP Inflow All-Time High",
            f"{ath_value:,.0f} crore INR" if ath_value is not None else "N/A",
        )
        st.caption(ath_detail)
    with col3:
        st.metric(
            "Industry Folio Growth Multiple",
            f"{folio_multiple:.2f}x" if folio_multiple is not None else "N/A",
        )
        st.caption(folio_detail)

    st.subheader("Assets and flows")
    aum_view = aum_years.loc[aum_years["fund_house"].isin(selected_houses)].copy()
    if aum_view.empty:
        st.info("Select at least one fund house with AUM data to display the AUM chart.")
    else:
        aum_view["snapshot"] = aum_view["date"].dt.strftime("%Y-%m-%d")
        fig = px.bar(
            aum_view.sort_values(["date", "fund_house"]),
            x="snapshot",
            y="aum_lakh_crore",
            color="fund_house",
            barmode="group",
            color_discrete_sequence=PALETTE,
            labels={
                "snapshot": "Snapshot date",
                "aum_lakh_crore": "AUM (lakh crore INR)",
                "fund_house": "Fund house",
            },
        )
        fig.update_xaxes(type="category")
        show_chart(
            style_figure(
                fig,
                "AUM by Fund House (lakh crore INR)",
                "Snapshot date",
                "AUM (lakh crore INR)",
                480,
            )
        )

    if valid_sip.empty:
        st.info("No monthly SIP inflows are available for the selected year range.")
    else:
        fig = px.area(
            valid_sip,
            x="month",
            y="sip_inflow_crore",
            labels={
                "month": "Month",
                "sip_inflow_crore": "SIP inflow (crore INR)",
            },
        )
        fig.update_traces(
            line={"color": TEAL, "width": 2.5},
            fillcolor="rgba(27, 154, 170, 0.20)",
        )
        if ath_value is not None:
            fig.add_annotation(
                x=ath_row["month"],
                y=ath_value,
                text=f"ATH: {ath_value:,.0f} crore INR",
                showarrow=True,
                arrowcolor=NAVY,
                bgcolor=LIGHT,
                bordercolor=TEAL,
                yshift=18,
            )
        fig.update_layout(hovermode="x unified")
        show_chart(
            style_figure(
                fig,
                "Monthly SIP Inflow Trend (crore INR)",
                "Month",
                "SIP inflow (crore INR)",
            )
        )

    left, right = st.columns([1, 1.25])
    with left:
        if valid_folios.empty:
            st.info("No industry folio data is available for the selected years.")
        else:
            fig = go.Figure()
            for column, label, color, width in [
                ("total_folios_crore", "Total", NAVY, 3),
                ("equity_folios_crore", "Equity", TEAL, 2),
                ("debt_folios_crore", "Debt", RED, 2),
            ]:
                fig.add_trace(
                    go.Scatter(
                        x=valid_folios["month"],
                        y=valid_folios[column],
                        name=label,
                        mode="lines",
                        line={"color": color, "width": width},
                    )
                )
            fig.update_layout(hovermode="x unified")
            show_chart(
                style_figure(
                    fig,
                    "Industry Folios: Total, Equity and Debt (crore)",
                    "Month",
                    "Folios (crore)",
                )
            )

    with right:
        heat_source = inflow_years.loc[
            inflow_years["category"].isin(selected_categories)
        ].copy()
        if heat_source.empty:
            st.info("Select at least one inflow category with data to display the heatmap.")
        else:
            heat_source["month_label"] = heat_source["month"].dt.strftime("%Y-%m")
            heat = heat_source.pivot_table(
                index="category",
                columns="month_label",
                values="net_inflow_crore",
                aggfunc="sum",
            ).sort_index(axis=1)
            values = heat.to_numpy(dtype=float)
            finite = np.isfinite(values)
            limit = max(float(np.abs(values[finite]).max()), 1.0) if finite.any() else 1.0
            fig = go.Figure(
                go.Heatmap(
                    z=values,
                    x=heat.columns,
                    y=heat.index,
                    zmin=-limit,
                    zmax=limit,
                    zmid=0,
                    colorscale=[(0, RED), (0.5, "#FFFFFF"), (1, TEAL)],
                    text=np.round(values, 0),
                    texttemplate="%{text:.0f}",
                    textfont={"size": 10},
                    colorbar={"title": "crore INR"},
                    hovertemplate="%{y}<br>%{x}<br>%{z:,.0f} crore INR<extra></extra>",
                )
            )
            show_chart(
                style_figure(
                    fig,
                    "Category Net Inflows (crore INR)",
                    "Month",
                    "Category",
                    430,
                )
            )


def render_fund_performance(data):
    st.title("Fund Performance")
    st.caption(
        "Scorecard metrics are precomputed; NAV analytics use observed trading days only."
    )
    st.sidebar.header("Performance filters")
    score = scorecard_view(data)
    panel = data["nav"]

    asset_options = [
        item for item in ["Equity", "Debt"] if item in set(score["asset_class"])
    ]
    house_options = sorted(score["fund_house"].dropna().unique())
    available_risks = set(score["risk_grade"].dropna())
    risk_options = [item for item in RISK_GRADES if item in available_risks]

    assets = st.sidebar.multiselect(
        "Asset category", asset_options, default=asset_options, key="perf_assets"
    )
    houses = st.sidebar.multiselect(
        "Fund houses", house_options, default=house_options, key="perf_houses"
    )
    risks = st.sidebar.multiselect(
        "Risk grades", risk_options, default=risk_options, key="perf_risks"
    )

    lower, upper = panel.index.min(), panel.index.max()
    raw_dates = st.sidebar.date_input(
        "NAV date range",
        value=(lower.date(), upper.date()),
        min_value=lower.date(),
        max_value=upper.date(),
        key="perf_dates",
    )
    start, end = normalize_date_range(raw_dates, lower, upper)

    mask = (
        score["asset_class"].isin(assets)
        & score["fund_house"].isin(houses)
        & score["risk_grade"].isin(risks)
    )
    filtered = score.loc[mask].sort_values("rank").copy()
    options = filtered["scheme_name"].tolist()
    defaults = score.nsmallest(3, "rank")["scheme_name"].tolist()
    defaults += filtered.head(3)["scheme_name"].tolist()
    chosen_names = dynamic_picker(
        "Funds for NAV and drawdown charts", options, defaults, "perf_funds"
    )

    st.subheader("Fund Scorecard")
    if filtered.empty:
        st.info("No schemes match the current category, fund-house and risk-grade filters.")
    else:
        columns = [
            "rank",
            "scheme_name",
            "fund_house",
            "category",
            "cagr_3yr_pct",
            "sharpe",
            "sortino",
            "alpha_annual_pct",
            "beta",
            "expense_ratio_pct",
            "max_drawdown_pct",
            "score",
        ]
        table = filtered[columns].copy()
        numeric_columns = [column for column in columns if column not in columns[:4]]
        table[numeric_columns] = table[numeric_columns].round(3)
        table = table.rename(
            columns={
                "cagr_3yr_pct": "3Y CAGR (%)",
                "alpha_annual_pct": "Annual alpha (%)",
                "expense_ratio_pct": "Expense ratio (%)",
                "max_drawdown_pct": "Max drawdown (%)",
            }
        )
        st.dataframe(table, width="stretch", hide_index=True)
        st.caption("Click a column header to sort. Returns, alpha and drawdown are in %.")

        scatter_source = filtered.dropna(subset=["cagr_3yr_pct", "sharpe", "score"])
        left, right = st.columns(2)
        with left:
            if scatter_source.empty:
                st.info("No complete CAGR, Sharpe and score observations to plot.")
            else:
                scatter_source = scatter_source.copy()
                scatter_source["score_size"] = scatter_source["score"].clip(lower=0) + 1
                fig = px.scatter(
                    scatter_source,
                    x="cagr_3yr_pct",
                    y="sharpe",
                    color="category",
                    size="score_size",
                    size_max=28,
                    hover_name="scheme_name",
                    hover_data={"fund_house": True, "score": ":.2f", "score_size": False},
                    labels={
                        "cagr_3yr_pct": "3-year CAGR (%)",
                        "sharpe": "Sharpe ratio (unitless)",
                        "category": "Category",
                    },
                    color_discrete_sequence=PALETTE,
                )
                fig.update_traces(marker={"opacity": 0.82})
                show_chart(
                    style_figure(
                        fig,
                        "3-Year CAGR (%) vs Sharpe Ratio",
                        "3-year CAGR (%)",
                        "Sharpe ratio (unitless)",
                    )
                )

        with right:
            expense_source = filtered.dropna(
                subset=["expense_ratio_pct", "cagr_3yr_pct"]
            )
            if expense_source.empty:
                st.info("No complete expense-ratio and CAGR observations to plot.")
            else:
                fig = px.scatter(
                    expense_source,
                    x="expense_ratio_pct",
                    y="cagr_3yr_pct",
                    color="category",
                    hover_name="scheme_name",
                    hover_data=["fund_house", "sharpe"],
                    labels={
                        "expense_ratio_pct": "Expense ratio (%)",
                        "cagr_3yr_pct": "3-year CAGR (%)",
                        "category": "Category",
                    },
                    color_discrete_sequence=PALETTE,
                )
                fig.update_traces(marker={"size": 11, "opacity": 0.82})
                show_chart(
                    style_figure(
                        fig,
                        "Expense Ratio (%) vs 3-Year CAGR (%)",
                        "Expense ratio (%)",
                        "3-year CAGR (%)",
                    )
                )

    st.subheader("NAV and Drawdown")
    if not chosen_names:
        st.info("Choose one or more funds to display rebased NAV and drawdown charts.")
        return

    name_to_code = filtered.set_index("scheme_name")["amfi_code"].to_dict()
    names = score.drop_duplicates("amfi_code").set_index("amfi_code")["scheme_name"].to_dict()
    codes = [int(name_to_code[name]) for name in chosen_names if name in name_to_code]
    codes = [code for code in codes if code in panel.columns]
    if not codes:
        st.info("No observed NAV history is available for the selected funds.")
        return

    prices = panel.loc[start:end, codes]
    series = []
    for code in codes:
        result = rebased(prices[code])
        if result is not None:
            result.name = fund_label(code, names)
            series.append(result)

    bench = data["benchmarks"]
    bench_view = bench.loc[
        bench["date"].between(start, end) & bench["index_name"].isin(BENCHMARKS)
    ]
    if not bench_view.empty:
        bench_panel = bench_view.pivot_table(
            index="date", columns="index_name", values="close_value", aggfunc="last"
        )
        for index_name in BENCHMARKS:
            if index_name in bench_panel:
                result = rebased(bench_panel[index_name])
                if result is not None:
                    result.name = index_name
                    series.append(result)

    if not series:
        st.info("The selected date range contains no usable NAV or benchmark observations.")
    else:
        rebased_data = pd.concat(series, axis=1).sort_index().dropna(how="all")
        fig = px.line(rebased_data, x=rebased_data.index, y=rebased_data.columns)
        for trace in fig.data:
            if trace.name in BENCHMARKS:
                trace.line.dash = "dash"
                trace.line.width = 2
        fig.update_layout(hovermode="x unified")
        show_chart(
            style_figure(
                fig,
                "Rebased NAV vs Benchmarks (index points; start = 100)",
                "Date",
                "Rebased value (index points)",
                500,
            )
        )

    drawdowns = []
    for code in codes:
        nav = prices[code].dropna()
        if not nav.empty:
            drawdown = (nav / nav.cummax() - 1) * 100
            drawdown.name = fund_label(code, names)
            drawdowns.append(drawdown)
    if not drawdowns:
        st.info("No drawdowns can be calculated for the current selection.")
    else:
        drawdown_data = pd.concat(drawdowns, axis=1).dropna(how="all")
        fig = px.line(
            drawdown_data,
            x=drawdown_data.index,
            y=drawdown_data.columns,
            color_discrete_sequence=[RED] + PALETTE,
        )
        fig.add_hline(y=0, line_color=NAVY, line_width=1)
        fig.update_layout(hovermode="x unified")
        show_chart(
            style_figure(
                fig,
                "NAV Drawdown Over Time (%)",
                "Date",
                "Drawdown (%)",
                440,
            )
        )


def render_investor_insights(data):
    st.title("Investor Insights")
    st.caption("Transaction demographics, geography, payment behaviour and SIP discipline.")
    st.sidebar.header("Investor filters")
    transactions = data["transactions"]

    state_options = sorted(transactions["state"].dropna().unique())
    ages = st.sidebar.multiselect(
        "Age groups", AGE_GROUPS, default=AGE_GROUPS, key="investor_ages"
    )
    states = st.sidebar.multiselect(
        "States", state_options, default=state_options, key="investor_states"
    )
    tiers = st.sidebar.multiselect(
        "City tiers", ["T30", "B30"], default=["T30", "B30"], key="investor_tiers"
    )
    types = st.sidebar.multiselect(
        "Transaction types",
        ["SIP", "Lumpsum", "Redemption"],
        default=["SIP", "Lumpsum", "Redemption"],
        key="investor_types",
    )
    lower = transactions["transaction_date"].min()
    upper = transactions["transaction_date"].max()
    raw_dates = st.sidebar.date_input(
        "Transaction date range",
        value=(lower.date(), upper.date()),
        min_value=lower.date(),
        max_value=upper.date(),
        key="investor_dates",
    )
    start, end = normalize_date_range(raw_dates, lower, upper)

    mask = (
        transactions["age_group"].isin(ages)
        & transactions["state"].isin(states)
        & transactions["city_tier"].isin(tiers)
        & transactions["transaction_type"].isin(types)
        & transactions["transaction_date"].between(start, end)
    )
    work = transactions.loc[mask].copy()
    if work.empty:
        st.warning("No transactions match the current filters. Broaden one or more selections.")

    st.subheader("Demographics and Geography")
    if work.empty:
        st.info("Age-group and gender mix will appear when transactions are selected.")
    else:
        mix = (
            work.groupby(["age_group", "gender"], observed=True)
            .size()
            .reset_index(name="count")
        )
        fig = px.bar(
            mix,
            x="age_group",
            y="count",
            color="gender",
            barmode="group",
            category_orders={"age_group": AGE_GROUPS},
            color_discrete_map={"Male": NAVY, "Female": TEAL, "Other": ORANGE},
            color_discrete_sequence=PALETTE,
            labels={"age_group": "Age group", "count": "Transactions (count)"},
        )
        show_chart(
            style_figure(
                fig,
                "Age Group and Gender Mix (transaction count)",
                "Age group",
                "Transactions (count)",
            )
        )

    sip_work = work.loc[work["transaction_type"].eq("SIP")]
    if sip_work.empty:
        st.info("No SIP transactions are selected; include SIP or broaden the other filters.")
    else:
        by_state = (
            sip_work.groupby("state")["amount_inr"].sum().div(10_000_000).reset_index()
        )
        by_state.columns = ["state", "amount_crore"]
        by_state = by_state.nlargest(15, "amount_crore").sort_values("amount_crore")
        fig = px.bar(
            by_state,
            x="amount_crore",
            y="state",
            orientation="h",
            color_discrete_sequence=[TEAL],
            labels={"state": "State", "amount_crore": "SIP amount (crore INR)"},
        )
        show_chart(
            style_figure(
                fig,
                "SIP Amount by State — Top 15 (crore INR)",
                "SIP amount (crore INR)",
                "State",
                490,
            )
        )

    st.subheader("Channel and Compliance Mix")
    tier_col, payment_col, kyc_col = st.columns(3)
    with tier_col:
        if work.empty:
            st.info("No city-tier data selected.")
        else:
            tier_mix = work.groupby("city_tier").size().reset_index(name="count")
            fig = px.pie(
                tier_mix,
                names="city_tier",
                values="count",
                hole=0.55,
                color="city_tier",
                color_discrete_map={"T30": NAVY, "B30": TEAL},
            )
            fig.update_traces(textinfo="label+percent")
            show_chart(style_figure(fig, "T30 vs B30 (transaction count)", height=350))
    with payment_col:
        if work.empty:
            st.info("No payment-mode data selected.")
        else:
            payments = (
                work.groupby("payment_mode")
                .size()
                .reset_index(name="count")
                .sort_values("count")
            )
            fig = px.bar(
                payments,
                x="count",
                y="payment_mode",
                orientation="h",
                color_discrete_sequence=[NAVY],
                labels={"count": "Transactions (count)", "payment_mode": "Payment mode"},
            )
            show_chart(style_figure(fig, "Payment Modes (transaction count)", height=350))
    with kyc_col:
        if work.empty:
            st.info("No KYC data selected.")
        else:
            kyc = work.groupby("kyc_status").size().reset_index(name="count")
            fig = px.pie(
                kyc,
                names="kyc_status",
                values="count",
                hole=0.55,
                color="kyc_status",
                color_discrete_map={"Verified": TEAL, "Pending": RED},
            )
            fig.update_traces(textinfo="label+percent")
            show_chart(style_figure(fig, "KYC Status (transaction count)", height=350))

    st.subheader("Investor Cohorts")
    if work.empty:
        st.info("Cohorts will appear when at least one transaction is selected.")
    else:
        first_year = transactions.groupby("investor_id")["transaction_date"].min().dt.year
        work["cohort"] = work["investor_id"].map(first_year).astype("Int64").astype(str)
        cohorts = work.groupby("cohort")["investor_id"].nunique().to_frame("n_investors")
        cohorts["avg_sip_inr"] = work.loc[
            work["transaction_type"].eq("SIP")
        ].groupby("cohort")["amount_inr"].mean()
        invested = work.loc[
            work["transaction_type"].isin(["SIP", "Lumpsum"])
        ].groupby("cohort")["amount_inr"].sum()
        cohorts["total_invested_cr"] = invested.div(10_000_000)
        cohorts["total_invested_cr"] = cohorts["total_invested_cr"].fillna(0)
        cohorts = cohorts.reset_index().sort_values("cohort")
        cohorts["avg_sip_inr"] = cohorts["avg_sip_inr"].round(0)
        cohorts["total_invested_cr"] = cohorts["total_invested_cr"].round(3)
        st.dataframe(cohorts, width="stretch", hide_index=True)
        st.caption(
            "Cohort is the investor's first-transaction year. Average SIP is per SIP "
            "transaction; invested totals exclude redemptions and are in crore INR."
        )

    st.subheader("SIP Continuity")
    continuity = data["continuity"].dropna(subset=["avg_gap_days"])
    if continuity.empty:
        st.info("No SIP continuity observations are available.")
    else:
        fig = px.histogram(
            continuity,
            x="avg_gap_days",
            nbins=30,
            color_discrete_sequence=[TEAL],
            labels={"avg_gap_days": "Average gap between SIPs (days)"},
        )
        fig.add_vline(
            x=35,
            line_dash="dash",
            line_color=RED,
            line_width=2,
            annotation_text="35-day risk threshold",
            annotation_position="top right",
        )
        fig.update_yaxes(title_text="Investors (count)")
        show_chart(
            style_figure(
                fig,
                "SIP Continuity: Average Gap Distribution (days)",
                "Average gap between SIPs (days)",
                "Investors (count)",
            )
        )
        at_risk = continuity["at_risk"].astype(str).str.lower().eq("true").sum()
        st.caption(
            f"Reference population: {len(continuity):,} SIP investors; "
            f"{at_risk:,} flagged at risk. This distribution is unfiltered."
        )


def render_risk_recommender(data):
    st.title("Risk & Recommender")
    st.caption(
        f"Daily historical risk, rolling Sharpe (Rf = {RF:.1%}, {TRADING_DAYS} trading days), "
        "concentration and return co-movement."
    )
    st.sidebar.header("Risk filters")
    score = scorecard_view(data)
    assets_options = [
        item for item in ["Equity", "Debt"] if item in set(score["asset_class"])
    ]
    assets = st.sidebar.multiselect(
        "Asset category", assets_options, default=assets_options, key="risk_assets"
    )
    window = st.sidebar.slider(
        "Rolling Sharpe window (trading days)",
        min_value=60,
        max_value=252,
        value=126,
        step=21,
        key="risk_window",
    )
    confidence = st.sidebar.radio(
        "VaR confidence", ["95%", "99%"], key="risk_var_confidence"
    )

    fund_table = score.loc[score["asset_class"].isin(assets)].sort_values("rank")
    options = fund_table["scheme_name"].tolist()
    defaults = score.nsmallest(5, "rank")["scheme_name"].tolist()
    defaults += fund_table.head(5)["scheme_name"].tolist()
    chosen_names = dynamic_picker(
        "Funds for rolling Sharpe and correlation", options, defaults, "risk_funds"
    )

    st.subheader("Historical Tail Risk")
    var_view = data["var"].copy()
    var_view["asset_class"] = var_view["amfi_code"].map(class_map(data))
    var_view["asset_class"] = var_view["asset_class"].fillna(var_view["category"])
    var_view = var_view.loc[var_view["asset_class"].isin(assets)]
    var_column = "var_95_pct" if confidence == "95%" else "var_99_pct"
    var_view = var_view.dropna(subset=[var_column])
    if var_view.empty:
        st.info("Select an asset category with VaR observations to display tail risk.")
    else:
        var_view = var_view.nsmallest(20, var_column).copy()
        names = score.drop_duplicates("amfi_code").set_index("amfi_code")["scheme_name"].to_dict()
        var_view["fund"] = var_view["amfi_code"].map(
            lambda code: fund_label(code, names)
        )
        value_columns = (
            ["var_95_pct", "cvar_95_pct"] if confidence == "95%" else ["var_99_pct"]
        )
        labels = {
            "var_95_pct": "VaR 95 (%)",
            "cvar_95_pct": "CVaR 95 (%)",
            "var_99_pct": "VaR 99 (%)",
        }
        long = var_view.melt(
            id_vars=["fund"], value_vars=value_columns, var_name="metric", value_name="value"
        )
        long["metric"] = long["metric"].map(labels)
        fig = px.bar(
            long,
            x="value",
            y="fund",
            color="metric",
            orientation="h",
            barmode="group",
            color_discrete_map={
                "VaR 95 (%)": NAVY,
                "CVaR 95 (%)": RED,
                "VaR 99 (%)": RED,
            },
            labels={"value": "Daily return threshold (%)", "fund": "Scheme"},
        )
        fig.add_vline(x=0, line_color=NAVY, line_width=1)
        fig.update_yaxes(categoryorder="total ascending")
        show_chart(
            style_figure(
                fig,
                f"Daily Historical VaR / CVaR — {confidence} Confidence (%)",
                "Daily return threshold (%)",
                "Scheme",
                max(480, 25 * var_view["fund"].nunique()),
            )
        )
        st.caption(
            "The 20 weakest tail-risk observations are shown. More negative values indicate "
            "larger estimated daily losses; values come directly from var_cvar_report.csv."
        )

    st.subheader("Rolling Risk-Adjusted Returns and Correlation")
    if not chosen_names:
        st.info("Choose at least one fund for rolling Sharpe and correlation analytics.")
    else:
        name_to_code = fund_table.set_index("scheme_name")["amfi_code"].to_dict()
        names = score.drop_duplicates("amfi_code").set_index("amfi_code")["scheme_name"].to_dict()
        codes = [int(name_to_code[name]) for name in chosen_names if name in name_to_code]
        panel = data["nav"]
        codes = [code for code in codes if code in panel.columns]
        if not codes:
            st.info("No observed NAV history is available for the selected funds.")
        else:
            rolling_series = []
            for code in codes:
                returns = panel[code].pct_change(fill_method=None)
                rolling_mean = returns.rolling(window, min_periods=window).mean()
                rolling_std = returns.rolling(window, min_periods=window).std()
                rolling_std = rolling_std.replace(0, np.nan)
                sharpe = (
                    (rolling_mean - RF / TRADING_DAYS)
                    / rolling_std
                    * np.sqrt(TRADING_DAYS)
                ).replace([np.inf, -np.inf], np.nan)
                sharpe.name = fund_label(code, names)
                rolling_series.append(sharpe)
            rolling = pd.concat(rolling_series, axis=1).dropna(how="all")
            if rolling.empty:
                st.info(
                    f"The selected funds need at least {window} return observations "
                    "before rolling Sharpe can be displayed."
                )
            else:
                fig = px.line(
                    rolling,
                    x=rolling.index,
                    y=rolling.columns,
                    color_discrete_sequence=PALETTE,
                )
                fig.add_hline(y=0, line_dash="dot", line_color=RED)
                fig.update_layout(hovermode="x unified")
                show_chart(
                    style_figure(
                        fig,
                        f"Rolling {window}-Day Sharpe Ratio (annualised; unitless)",
                        "Date",
                        "Rolling Sharpe ratio (unitless)",
                        450,
                    )
                )

            returns = panel[codes].pct_change(fill_method=None)
            correlation = returns.corr()
            if correlation.dropna(how="all").empty:
                st.info("Insufficient overlapping return observations to compute correlation.")
            else:
                labels_for_codes = [fund_label(code, names) for code in codes]
                correlation.index = labels_for_codes
                correlation.columns = labels_for_codes
                fig = go.Figure(
                    go.Heatmap(
                        z=correlation.to_numpy(),
                        x=correlation.columns,
                        y=correlation.index,
                        zmin=-1,
                        zmax=1,
                        zmid=0,
                        colorscale=[(0, RED), (0.5, "#FFFFFF"), (1, TEAL)],
                        text=correlation.round(2).to_numpy(),
                        texttemplate="%{text:.2f}",
                        colorbar={"title": "Coefficient"},
                        hovertemplate="%{y}<br>%{x}<br>Correlation: %{z:.2f}<extra></extra>",
                    )
                )
                show_chart(
                    style_figure(
                        fig,
                        "Daily NAV Return Correlation (coefficient; unitless)",
                        "Scheme",
                        "Scheme",
                        max(430, 75 * len(codes)),
                    )
                )

    st.subheader("Sector Concentration")
    if "Equity" not in assets:
        st.info("Sector HHI is available for equity schemes; include Equity to display it.")
    elif data["hhi"].empty:
        st.info("No sector HHI observations are available.")
    else:
        hhi = data["hhi"].nlargest(20, "hhi_sector").sort_values("hhi_sector").copy()
        hhi["fund"] = hhi["scheme_name"].map(shorten)
        fig = px.bar(
            hhi,
            x="hhi_sector",
            y="fund",
            color="band",
            orientation="h",
            hover_data={
                "top_sector": True,
                "top_sector_weight": ":.2f",
                "n_sectors": True,
                "fund": False,
            },
            color_discrete_map={
                "Concentrated": RED,
                "Moderately Concentrated": ORANGE,
                "Moderately concentrated": ORANGE,
                "Diversified": TEAL,
                "Unconcentrated": TEAL,
            },
            color_discrete_sequence=PALETTE,
            labels={
                "hhi_sector": "Sector HHI (index points, 0–10,000)",
                "fund": "Scheme",
                "band": "Concentration band",
                "top_sector_weight": "Top-sector weight (%)",
            },
        )
        show_chart(
            style_figure(
                fig,
                "Sector HHI Concentration — Top 20 (index points)",
                "Sector HHI (index points, 0–10,000)",
                "Scheme",
                680,
            )
        )

    st.divider()
    st.subheader("Fund Recommender")
    st.caption("Rule-based shortlist using the fund scorecard and your selected risk appetite.")
    risk_appetite = st.radio(
        "Risk Appetite", ["Low", "Moderate", "High"], index=1, key="rec_risk", horizontal=True
    )
    top_n = st.slider("Top N Funds", 1, 10, 3, key="rec_top_n")
    try:
        result = cached_recommendation(risk_appetite, int(top_n))
        if result is None or result.empty:
            st.info("No recommendations match the selected inputs.")
        else:
            expected = [
                "pick",
                "scorecard_rank",
                "scheme_name",
                "fund_house",
                "category",
                "risk_grade",
                "sharpe",
                "cagr_3yr_pct",
                "expense_ratio_pct",
                "max_drawdown_pct",
            ]
            columns = [column for column in expected if column in result.columns]
            display = result[columns].copy() if columns else result.copy()
            for column in ["sharpe", "cagr_3yr_pct", "expense_ratio_pct", "max_drawdown_pct"]:
                if column in display:
                    display[column] = display[column].round(3)
            display = display.rename(
                columns={
                    "scorecard_rank": "Scorecard rank",
                    "scheme_name": "Scheme",
                    "fund_house": "Fund house",
                    "risk_grade": "Risk grade",
                    "cagr_3yr_pct": "3Y CAGR (%)",
                    "expense_ratio_pct": "Expense ratio (%)",
                    "max_drawdown_pct": "Max drawdown (%)",
                }
            )
            st.dataframe(display, width="stretch", hide_index=True)
    except Exception as exc:
        st.warning(f"The recommender is temporarily unavailable: {exc}")
    st.info(
        "Educational disclaimer: this shortlist is not personalised investment advice. "
        "Consider your objectives, horizon, liquidity needs and consult a qualified adviser."
    )


def main():
    st.set_page_config(
        page_title="Bluestock MF Analytics", page_icon="📊", layout="wide"
    )
    inject_css()
    st.sidebar.markdown("## Bluestock\n### Mutual Fund Analytics")
    page = st.sidebar.radio(
        "Navigation",
        ["Market Overview", "Fund Performance", "Investor Insights", "Risk & Recommender"],
        key="nav_page",
    )
    st.sidebar.divider()
    data = load_data()

    pages = {
        "Market Overview": render_market_overview,
        "Fund Performance": render_fund_performance,
        "Investor Insights": render_investor_insights,
        "Risk & Recommender": render_risk_recommender,
    }
    pages[page](data)
    footer()


if __name__ == "__main__":
    main()
