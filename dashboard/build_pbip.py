"""Generate the Bluestock Power BI project (PBIP: TMDL model + PBIR report).

Usage:  python dashboard/build_pbip.py [--data-dir PATH]

Output goes to dashboard/pbip/ (generated, not meant to be committed: it holds
the absolute data folder in the DataFolder parameter, which can also be edited
in Power BI via Transform data > Edit parameters).
"""
import argparse
import json
import shutil
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "bluestock_mf_dashboard"
OUT = HERE / "pbip"
SM = OUT / f"{NAME}.SemanticModel"
RP = OUT / f"{NAME}.Report"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"

NAVY, TEAL, SLATE, RED, AMBER = "#1F2A44", "#1B9AAA", "#5D6D7E", "#C0392B", "#F2C14E"


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(content, str):
        content = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(content, encoding="utf-8")


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "bluestock/" + key))


def hexid(key):
    return uuid.uuid5(uuid.NAMESPACE_URL, "bluestock/" + key).hex[:20]


# --------------------------------------------------------------------------
# Semantic model
# --------------------------------------------------------------------------
T, I, D, DT = "string", "int64", "double", "dateTime"
MTYPE = {T: "type text", I: "Int64.Type", D: "type number", DT: "type date"}


def cols(spec):
    """'a:i b:d c:t d:D' -> [(name, type)]"""
    code = {"t": T, "i": I, "d": D, "D": DT}
    return [(p.split(":")[0], code[p.split(":")[1]]) for p in spec.split()]


TABLES = {
    "dim_fund": ("01_fund_master.csv", cols(
        "amfi_code:i fund_house:t scheme_name:t category:t sub_category:t plan:t launch_date:D "
        "benchmark:t expense_ratio_pct:d exit_load_pct:d min_sip_amount:i min_lumpsum_amount:i "
        "fund_manager:t risk_category:t sebi_category_code:t")),
    "fact_nav": ("02_nav_history.csv", cols("amfi_code:i date:D nav:d is_filled:i")),
    "fact_aum": ("03_aum_by_fund_house.csv", cols(
        "date:D fund_house:t aum_lakh_crore:d aum_crore:d num_schemes:i")),
    "fact_sip": ("04_monthly_sip_inflows.csv", cols(
        "month:D sip_inflow_crore:d active_sip_accounts_crore:d new_sip_accounts_lakh:d "
        "sip_aum_lakh_crore:d yoy_growth_pct:d")),
    "fact_category": ("05_category_inflows.csv", cols("month:D category:t net_inflow_crore:d")),
    "fact_folios": ("06_industry_folio_count.csv", cols(
        "month:D total_folios_crore:d equity_folios_crore:d debt_folios_crore:d "
        "hybrid_folios_crore:d others_folios_crore:d")),
    "fact_performance": ("07_scheme_performance.csv", cols(
        "amfi_code:i scheme_name:t fund_house:t category:t plan:t return_1yr_pct:d return_3yr_pct:d "
        "return_5yr_pct:d benchmark_3yr_pct:d alpha:d beta:d sharpe_ratio:d sortino_ratio:d "
        "std_dev_ann_pct:d max_drawdown_pct:d aum_crore:d expense_ratio_pct:d morningstar_rating:i "
        "risk_grade:t expense_ratio_flag:t anomaly_flags:t")),
    "fact_transactions": ("08_investor_transactions.csv", cols(
        "investor_id:t transaction_date:D amfi_code:i transaction_type:t amount_inr:d state:t city:t "
        "city_tier:t age_group:t gender:t annual_income_lakh:d payment_mode:t kyc_status:t")),
    "fact_holdings": ("09_portfolio_holdings.csv", cols(
        "amfi_code:i stock_symbol:t stock_name:t sector:t weight_pct:d market_value_cr:d "
        "current_price_inr:d portfolio_date:D")),
    "fact_benchmark": ("10_benchmark_indices.csv", cols("date:D index_name:t close_value:d")),
    "fund_scorecard": ("fund_scorecard.csv", cols(
        "rank:i amfi_code:i scheme_name:t fund_house:t category:t cagr_3yr_pct:d sharpe:d sortino:d "
        "alpha_annual_pct:d beta:d expense_ratio_pct:d max_drawdown_pct:d rank_3yr_return:d "
        "rank_sharpe:d rank_alpha:d rank_expense:d rank_drawdown:d score:d")),
}

BENCHMARK_MAP = {
    "NIFTY 50 TRI": "NIFTY50", "NIFTY 100 TRI": "NIFTY100", "NIFTY 500 TRI": "NIFTY500",
    "NIFTY Midcap 150 TRI": "NIFTY_MIDCAP150", "BSE 250 SmallCap TRI": "BSE_SMALLCAP",
    "CRISIL Liquid Fund AI Index": "CRISIL_LIQUID", "CRISIL Dynamic Gilt Index": "CRISIL_GILT",
}

RUPEE = "\u20b9"
MEASURES = [
    # name, DAX, format
    ("AUM (Lakh Cr)", """
VAR d = CALCULATE ( MAX ( fact_aum[date] ), REMOVEFILTERS ( fact_aum[fund_house] ) )
RETURN CALCULATE ( SUM ( fact_aum[aum_lakh_crore] ), fact_aum[date] = d )""", "#,##0.00"),
    ("Total AUM", "[AUM (Lakh Cr)]", f'{RUPEE}#,##0.00" L Cr"'),
    ("Schemes", """
VAR d = CALCULATE ( MAX ( fact_aum[date] ), REMOVEFILTERS ( fact_aum[fund_house] ) )
RETURN CALCULATE ( SUM ( fact_aum[num_schemes] ), fact_aum[date] = d )""", "#,##0"),
    ("SIP Inflows (Latest Month)", """
VAR d = MAX ( fact_sip[month] )
RETURN CALCULATE ( SUM ( fact_sip[sip_inflow_crore] ), fact_sip[month] = d )""", f'{RUPEE}#,##0" Cr"'),
    ("Folios (Latest Month)", """
VAR d = MAX ( fact_folios[month] )
RETURN CALCULATE ( SUM ( fact_folios[total_folios_crore] ), fact_folios[month] = d )""", '#,##0.00" Cr"'),
    ("SIP Inflow (Cr)", "SUM ( fact_sip[sip_inflow_crore] )", "#,##0"),
    ("Nifty 50 (Month End)", """
VAR d = CALCULATE ( MAX ( fact_benchmark[date] ), fact_benchmark[index_name] = "NIFTY50" )
RETURN CALCULATE ( AVERAGE ( fact_benchmark[close_value] ), fact_benchmark[index_name] = "NIFTY50", fact_benchmark[date] = d )""", "#,##0"),
    ("Net Inflow (Cr)", "SUM ( fact_category[net_inflow_crore] )", "#,##0"),
    ("FY25 Net Inflow (Cr)", """
CALCULATE (
    SUM ( fact_category[net_inflow_crore] ),
    REMOVEFILTERS ( DimDate ),
    DATESBETWEEN ( DimDate[Date], DATE ( 2024, 4, 1 ), DATE ( 2025, 3, 31 ) )
)""", "#,##0"),
    ("Top 5 FY25 Net Inflow (Cr)", """
VAR r = RANKX ( ALLSELECTED ( fact_category[category] ), [FY25 Net Inflow (Cr)],, DESC )
RETURN IF ( HASONEVALUE ( fact_category[category] ) && r <= 5, [FY25 Net Inflow (Cr)] )""", "#,##0"),
    ("3Y Return %", "AVERAGE ( fact_performance[return_3yr_pct] )", '0.00"%"'),
    ("Std Dev %", "AVERAGE ( fact_performance[std_dev_ann_pct] )", '0.00"%"'),
    ("Scheme AUM (Cr)", "SUM ( fact_performance[aum_crore] )", "#,##0"),
    ("Sharpe", "AVERAGE ( fact_performance[sharpe_ratio] )", "0.00"),
    ("Max Drawdown %", "AVERAGE ( fact_performance[max_drawdown_pct] )", '0.00"%"'),
    ("Selected Fund Code", """
IF (
    HASONEVALUE ( dim_fund[amfi_code] ),
    VALUES ( dim_fund[amfi_code] ),
    MAXX (
        TOPN ( 1, VALUES ( dim_fund[amfi_code] ), CALCULATE ( MAX ( fund_scorecard[score] ) ), DESC ),
        dim_fund[amfi_code]
    )
)""", "0"),
    ("Fund NAV (rebased 100)", """
VAR c = [Selected Fund Code]
VAR b = CALCULATE ( MIN ( fact_nav[date] ), ALLSELECTED ( DimDate ), dim_fund[amfi_code] = c )
VAR basev = CALCULATE ( AVERAGE ( fact_nav[nav] ), REMOVEFILTERS ( DimDate ), DimDate[Date] = b, dim_fund[amfi_code] = c )
VAR cur = CALCULATE ( AVERAGE ( fact_nav[nav] ), dim_fund[amfi_code] = c )
RETURN DIVIDE ( cur, basev ) * 100""", "#,##0.0"),
    ("Benchmark (rebased 100)", """
VAR c = [Selected Fund Code]
VAR idx = CALCULATE ( MAX ( dim_fund[benchmark_index] ), dim_fund[amfi_code] = c )
VAR b = CALCULATE ( MIN ( fact_nav[date] ), ALLSELECTED ( DimDate ), dim_fund[amfi_code] = c )
VAR basev = CALCULATE ( AVERAGE ( fact_benchmark[close_value] ), REMOVEFILTERS ( DimDate ), DimDate[Date] = b, fact_benchmark[index_name] = idx )
VAR cur = CALCULATE ( AVERAGE ( fact_benchmark[close_value] ), fact_benchmark[index_name] = idx )
RETURN IF ( NOT ISBLANK ( [Fund NAV (rebased 100)] ), DIVIDE ( cur, basev ) * 100 )""", "#,##0.0"),
    ("NAV Chart Title", """
VAR c = [Selected Fund Code]
VAR s = CALCULATE ( MAX ( dim_fund[scheme_name] ), dim_fund[amfi_code] = c )
VAR idx = CALCULATE ( MAX ( dim_fund[benchmark_index] ), dim_fund[amfi_code] = c )
RETURN SUBSTITUTE ( s, " - Growth", "" ) & " vs " & COALESCE ( idx, "no matching index" )""", None),
    ("NAV", "AVERAGE ( fact_nav[nav] )", "#,##0.00"),
    ("Transaction Amount (Cr)", "DIVIDE ( SUM ( fact_transactions[amount_inr] ), 10000000 )", "#,##0.00"),
    ("Transaction Count", "COUNTROWS ( fact_transactions )", "#,##0"),
    ("Average SIP Amount (INR)", """
CALCULATE ( AVERAGE ( fact_transactions[amount_inr] ), fact_transactions[transaction_type] = "SIP" )""", f'{RUPEE}#,##0'),
]


def q(name):
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


def indent(text, n):
    return "\n".join("\t" * n + line for line in text.strip("\n").split("\n"))


def column_tmdl(name, typ, source=None, extra=()):
    out = [f"\tcolumn {q(name)}", f"\t\tdataType: {typ}"]
    if typ == DT:
        out.append("\t\tformatString: yyyy-mm-dd")
    out += [f"\t\t{e}" for e in extra]
    out += [f"\t\tlineageTag: {uid('col/' + name + source if source else 'col/' + name)}",
            "\t\tsummarizeBy: none", f"\t\tsourceColumn: {name}", ""]
    return "\n".join(out)


def m_table(table, file, columns):
    types = ", ".join(f'{{"{c}", {MTYPE[t]}}}' for c, t in columns)
    steps = [
        f'Source = Csv.Document(File.Contents(DataFolder & "{file}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'Typed = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")',
    ]
    last = "Typed"
    if table == "dim_fund":
        pairs = ", ".join(f'{k} = "{v}"' if k.isidentifier() else f'#"{k}" = "{v}"'
                          for k, v in BENCHMARK_MAP.items())
        steps[-1] += ","
        steps.append(f'Mapped = Table.AddColumn(Typed, "benchmark_index", each Record.FieldOrDefault([{pairs}], [benchmark], null), type text)')
        last = "Mapped"
    return "let\n\t" + "\n\t".join(steps) + f"\nin\n\t{last}"


def table_tmdl(table, columns, m, extra_head=(), measures=()):
    out = [f"table {table}"] + [f"\t{h}" for h in extra_head] + [f"\tlineageTag: {uid('table/' + table)}", ""]
    for name, dax, fmt in measures:
        out.append(f"\tmeasure {q(name)} =")
        out.append(indent(dax, 3))
        if fmt:
            out.append("\t\tformatString: " + fmt)
        out += [f"\t\tlineageTag: {uid('measure/' + name)}", ""]
    for c, t, *x in columns:
        out.append(column_tmdl(c, t, table, x[0] if x else ()))
    out += [f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource =", indent(m, 4), ""]
    return "\n".join(out)


def build_model(data_dir):
    write(SM / "definition.pbism", {
        "$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}})
    write(SM / ".platform", platform("SemanticModel"))
    d = SM / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
    names = list(TABLES) + ["DimDate", "_Measures"]
    write(d / "model.tmdl", "\n".join(
        ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
         "\tsourceQueryCulture: en-US", "", "annotation __PBI_TimeIntelligenceEnabled = 0", ""]
        + [f"ref table {n}" for n in names] + [""]))
    folder = str(data_dir).rstrip("\\/") + "\\"
    write(d / "expressions.tmdl",
          f'expression DataFolder = "{folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n'
          f"\tlineageTag: {uid('expr/DataFolder')}\n")

    for table, (file, columns) in TABLES.items():
        all_cols = columns + ([("benchmark_index", T)] if table == "dim_fund" else [])
        write(d / "tables" / f"{table}.tmdl", table_tmdl(table, all_cols, m_table(table, file, columns)))

    date_m = """let
	Start = #date(2022, 1, 1),
	Days = List.Dates(Start, Duration.Days(#date(2026, 12, 31) - Start) + 1, #duration(1, 0, 0, 0)),
	AsTable = Table.FromList(Days, Splitter.SplitByNothing(), type table [Date = date]),
	Year = Table.AddColumn(AsTable, "year", each Date.Year([Date]), Int64.Type),
	Quarter = Table.AddColumn(Year, "quarter", each "Q" & Text.From(Date.QuarterOfYear([Date])), type text),
	YearMonth = Table.AddColumn(Quarter, "year_month", each Date.ToText([Date], "yyyy-MM"), type text)
in
	YearMonth"""
    write(d / "tables" / "DimDate.tmdl", table_tmdl(
        "DimDate", [("Date", DT, ["isKey"]), ("year", I), ("quarter", T), ("year_month", T)],
        date_m, extra_head=["dataCategory: Time"]))

    measures_m = 'let\n\tSource = #table(type table [Value = Int64.Type], {{1}})\nin\n\tSource'
    write(d / "tables" / "_Measures.tmdl", table_tmdl(
        "_Measures", [("Value", I, ["isHidden"])], measures_m, measures=MEASURES))

    rels = []
    for t in ["fact_nav", "fact_performance", "fact_transactions", "fact_holdings", "fund_scorecard"]:
        rels.append((f"{t}.amfi_code", "dim_fund.amfi_code"))
    for t, c in [("fact_nav", "date"), ("fact_aum", "date"), ("fact_sip", "month"),
                 ("fact_category", "month"), ("fact_folios", "month"),
                 ("fact_transactions", "transaction_date"), ("fact_holdings", "portfolio_date"),
                 ("fact_benchmark", "date")]:
        rels.append((f"{t}.{c}", "DimDate.Date"))
    write(d / "relationships.tmdl", "\n".join(
        f"relationship {uid('rel/' + a + b)}\n\tfromColumn: {a}\n\ttoColumn: {b}\n" for a, b in rels))


def platform(kind):
    return {"$schema": SCHEMA + "gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": kind, "displayName": NAME},
            "config": {"version": "2.0", "logicalId": uid(kind)}}


# --------------------------------------------------------------------------
# Report helpers
# --------------------------------------------------------------------------
def lit(v):
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, int):
        s = f"{v}L"
    elif isinstance(v, float):
        s = f"{v}D"
    else:
        s = "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(c):
    return {"solid": {"color": lit(c)}}


def props(**kw):
    return [{"properties": kw}]


def col(table, name):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def mea(name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}


def proj(ref, label=None, active=False):
    """ref: 'table.column' or '[Measure]'"""
    if ref.startswith("["):
        name = ref[1:-1]
        p = {"field": mea(name), "queryRef": f"_Measures.{name}", "nativeQueryRef": name}
    else:
        table, name = ref.split(".", 1)
        p = {"field": col(table, name), "queryRef": ref, "nativeQueryRef": name}
        if active:
            p["active"] = True
    if label:
        p["displayName"] = label
    return p


FOOTNOTE = ("Note: NAV and investor transaction data are simulated (dataset note). "
            "Nifty and other index values are as given in the supplied dataset.")


class Page:
    def __init__(self, key, title, subtitle, **extra):
        self.name = hexid("page/" + key)
        self.title = title
        self.visuals = []
        self.extra = extra
        self.text("footnote", 16, 704, 900, 36, [(FOOTNOTE, SLATE, 8, False)])
        self.text("wordmark", 16, 8, 176, 58, [("Blue", TEAL, 24, True), ("stock", NAVY, 24, True)])
        self.text("title", 196, 2, 500, 42, [(title, NAVY, 18, True)])
        self.text("subtitle", 196, 40, 500, 32, [(subtitle, SLATE, 9, False)])

    def add(self, key, x, y, w, h, visual, filters=None):
        n = len(self.visuals)
        # Slicers sit on top: otherwise the hover header of the visual below them
        # (drawn just above its top edge) swallows clicks on the slicer dropdown.
        z = n * 100 + (10000 if visual["visualType"] == "slicer" else 0)
        v = {"$schema": SCHEMA + "item/report/definition/visualContainer/2.4.0/schema.json",
             "name": hexid(self.name + key),
             "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": n * 100},
             "visual": visual}
        if filters:
            v["filterConfig"] = {"filters": filters}
        self.visuals.append(v)

    def text(self, key, x, y, w, h, runs):
        style = lambda c, s, b: {"color": c, "fontSize": f"{s}pt",
                                 "fontWeight": "bold" if b else "normal", "fontFamily": "Segoe UI"}
        self.add(key, x, y, w, h, {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": [
                {"textRuns": [{"value": t, "textStyle": style(c, s, b)} for t, c, s, b in runs]}]}}]},
            "visualContainerObjects": {"background": props(show=lit(False)), "title": props(show=lit(False))},
        })

    def visual(self, key, vtype, x, y, w, h, roles, title=None, sort=None, objects=None,
               filters=None, tooltip=True, title_measure=None, header=True):
        state = {r: {"projections": [proj(p) if isinstance(p, str) else proj(*p) for p in ps]}
                 for r, ps in roles.items()}
        v = {"visualType": vtype, "query": {"queryState": state}, "drillFilterOtherVisuals": True}
        if sort:
            ref, direction = sort
            v["query"]["sortDefinition"] = {"sort": [{"field": proj(ref)["field"], "direction": direction}],
                                            "isDefaultSort": False}
        if objects:
            v["objects"] = objects
        vco = {}
        if title_measure:
            vco["title"] = props(show=lit(True), text={"expr": mea(title_measure)})
        elif title:
            vco["title"] = props(show=lit(True), text=lit(title))
        if tooltip:
            vco["visualTooltip"] = props(show=lit(True))
        if not header:
            vco["visualHeader"] = props(show=lit(False))
        v["visualContainerObjects"] = vco
        self.add(key, x, y, w, h, v, filters)

    def slicer(self, key, x, ref, title, w=180, y=4, h=68, single=False):
        objects = {"data": props(mode=lit("Dropdown")), "header": props(show=lit(False))}
        if single:
            objects["selection"] = props(strictSingleSelect=lit(True))
        self.visual(key, "slicer", x, y, w, h, {"Values": [ref]}, title=title, objects=objects, tooltip=False)

    def card(self, key, x, y, w, h, measure, title, size=28.0):
        self.visual(key, "card", x, y, w, h, {"Values": [measure]}, title=title, tooltip=False, header=False,
                    objects={"labels": props(fontSize=lit(float(size)), labelDisplayUnits=lit(1.0)),
                             "categoryLabels": props(show=lit(False))})

    def write(self, base):
        d = base / self.name
        page = {"$schema": SCHEMA + "item/report/definition/page/2.0.0/schema.json",
                "name": self.name, "displayName": self.title, "displayOption": "FitToPage",
                "height": 740, "width": 1280,
                "objects": {"background": props(color=color("#F3F5F8"), transparency=lit(0.0))}}
        page.update(self.extra)
        write(d / "page.json", page)
        for v in self.visuals:
            write(d / "visuals" / v["name"] / "visual.json", v)


def year_filter(key):
    return {"name": hexid("filter/year/" + key), "field": col("DimDate", "year"), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "d", "Entity": "DimDate", "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "year"}}],
                           "Values": [[{"Literal": {"Value": f"{y}L"}}] for y in range(2022, 2026)]}}}]}}


def labels_on(units=1.0):
    return {"labels": props(show=lit(True), labelDisplayUnits=lit(units))}


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
def page_overview():
    p = Page("overview", "Industry Overview",
             "AUM and schemes: latest quarter-end snapshot in selection. SIP and folios: latest month.",
             filterConfig={"filters": [year_filter("p1")]})
    p.slicer("s_year", 860, "DimDate.year", "Year", w=160)
    p.slicer("s_house", 1030, "fact_aum.fund_house", "Fund house (AUM)", w=238)
    w = 305
    p.card("k_aum", 16, 74, w, 104, "[Total AUM]", "AUM (10 tracked fund houses)")
    p.card("k_sip", 331, 74, w, 104, "[SIP Inflows (Latest Month)]", "SIP Inflows (latest month)")
    p.card("k_fol", 646, 74, w, 104, "[Folios (Latest Month)]", "Folios")
    p.card("k_sch", 961, 74, 307, 104, "[Schemes]", "Schemes (10 tracked fund houses)")
    p.text("n_aum", 16, 180, w, 30, [("Whole-industry reference (project brief): \u20b981L Cr", SLATE, 8, False)])
    p.text("n_sch", 961, 180, 307, 30, [("Whole-industry reference (project brief): 1,908 schemes", SLATE, 8, False)])
    p.visual("trend", "lineChart", 16, 214, 620, 490,
             {"Category": ["DimDate.year_month"], "Y": [("[AUM (Lakh Cr)]", "AUM (\u20b9 lakh crore)")],
              "Tooltips": ["[Schemes]"]},
             title="AUM trend 2022-2025, 10 tracked fund houses (\u20b9 lakh crore)", sort=("DimDate.year_month", "Ascending"),
             objects={"categoryAxis": props(axisType=lit("Categorical")),
                      "lineStyles": props(showMarker=lit(True))})
    p.visual("amc", "clusteredBarChart", 652, 214, 616, 490,
             {"Category": ["fact_aum.fund_house"], "Y": [("[AUM (Lakh Cr)]", "AUM (\u20b9 lakh crore)")],
              "Tooltips": ["[Schemes]"]},
             title="AUM by AMC, 10 tracked fund houses (\u20b9 lakh crore)", sort=("[AUM (Lakh Cr)]", "Descending"),
             objects=labels_on())
    return p


def page_performance():
    p = Page("performance", "Fund Performance",
             "Right-click a scheme > Drill through > NAV Detail. Click a row to chart it.")
    p.slicer("s_house", 720, "dim_fund.fund_house", "Fund house", w=220)
    p.slicer("s_cat", 950, "dim_fund.category", "Category", w=154)
    p.slicer("s_plan", 1114, "dim_fund.plan", "Plan", w=154)
    p.visual("scatter", "scatterChart", 16, 74, 620, 330,
             {"Category": ["dim_fund.scheme_name"], "Series": ["dim_fund.category"],
              "X": [("[3Y Return %]", "3Y return % p.a.")], "Y": [("[Std Dev %]", "Std dev % (annualised)")],
              "Size": [("[Scheme AUM (Cr)]", "AUM (\u20b9 Cr)")], "Tooltips": ["[Sharpe]"]},
             title="Reported return (X) vs risk (Y), bubble = scheme AUM",
             objects={"valueAxis": props(start=lit(-4.0), end=lit(32.0)),
                      "categoryAxis": props(start=lit(2.0), end=lit(30.0))})
    p.visual("nav", "lineChart", 652, 74, 616, 330,
             {"Category": ["DimDate.Date"],
              "Y": [("[Fund NAV (rebased 100)]", "Fund NAV"), ("[Benchmark (rebased 100)]", "Benchmark (supplied dataset)")]},
             title_measure="NAV Chart Title", sort=("DimDate.Date", "Ascending"))
    p.visual("table", "tableEx", 16, 418, 1252, 288,
             {"Values": [("fund_scorecard.rank", "Rank"), ("dim_fund.scheme_name", "Scheme"),
                         ("dim_fund.fund_house", "Fund house"), ("dim_fund.category", "Category"),
                         ("dim_fund.plan", "Plan"), ("fund_scorecard.score", "Score"),
                         ("fund_scorecard.cagr_3yr_pct", "3Y CAGR %"), ("fund_scorecard.sharpe", "Sharpe"),
                         ("fund_scorecard.sortino", "Sortino"), ("fund_scorecard.alpha_annual_pct", "Alpha %"),
                         ("fund_scorecard.max_drawdown_pct", "Max DD %"),
                         ("fund_scorecard.expense_ratio_pct", "Expense %")]},
             title="Fund scorecard, computed from simulated NAV (click a header to sort). Chart above uses reported figures.", sort=("fund_scorecard.rank", "Ascending"))
    return p


def page_investor():
    p = Page("investor", "Investor Analytics", "Investor transactions, Jan 2024 to May 2025. Amounts in \u20b9 crore.")
    p.slicer("s_state", 720, "fact_transactions.state", "State", w=220)
    p.slicer("s_age", 950, "fact_transactions.age_group", "Age group", w=154)
    p.slicer("s_tier", 1114, "fact_transactions.city_tier", "City tier", w=154)
    p.visual("state", "clusteredBarChart", 16, 74, 620, 346,
             {"Category": ["fact_transactions.state"], "Y": [("[Transaction Amount (Cr)]", "Amount (\u20b9 Cr)")],
              "Tooltips": ["[Transaction Count]"]},
             title="Transaction amount by state (\u20b9 Cr)", sort=("[Transaction Amount (Cr)]", "Descending"),
             objects=labels_on())
    p.visual("donut", "donutChart", 652, 74, 616, 346,
             {"Category": ["fact_transactions.transaction_type"],
              "Y": [("[Transaction Amount (Cr)]", "Amount (\u20b9 Cr)")], "Tooltips": ["[Transaction Count]"]},
             title="SIP / Lumpsum / Redemption split by amount",
             objects={"labels": props(show=lit(True), labelStyle=lit("Category, percent of total"))})
    p.visual("age", "clusteredColumnChart", 16, 432, 620, 276,
             {"Category": ["fact_transactions.age_group"],
              "Y": [("[Average SIP Amount (INR)]", "Average SIP (\u20b9)")], "Tooltips": ["[Transaction Count]"]},
             title="Average SIP amount by age group (\u20b9)", sort=("fact_transactions.age_group", "Ascending"),
             objects=labels_on())
    p.visual("monthly", "lineChart", 652, 432, 616, 276,
             {"Category": ["DimDate.year_month"], "Y": [("[Transaction Count]", "Transactions")],
              "Tooltips": ["[Transaction Amount (Cr)]"]},
             title="Monthly transaction volume (count)", sort=("DimDate.year_month", "Ascending"),
             objects={"categoryAxis": props(axisType=lit("Categorical"))})
    return p


def heat_objects():
    measure = mea("Net Inflow (Cr)")

    def stop(c, value=None):
        s = {"color": {"Literal": {"Value": f"'{c}'"}}}
        if value is not None:
            s["value"] = {"Literal": {"Value": f"{value}D"}}
        return s

    rule = {"FillRule": {"Input": measure, "FillRule": {"linearGradient2": {
        "min": stop("#FFFFFF", 0), "max": stop("#1B9AAA", 12000),
        "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}
    return {
        "values": [{"properties": {"backColor": {"solid": {"color": {"expr": rule}}}},
                    "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                 "metadata": "_Measures.Net Inflow (Cr)"}}],
        "subTotals": props(rowSubtotals=lit(False), columnSubtotals=lit(False)),
        "grid": props(textSize=lit(8.0)),
    }


def page_trends():
    p = Page("trends", "SIP & Market Trends",
             "SIP 2022-2025 with Nifty 50 month-end close (supplied dataset). Category data: FY25 only.",
             filterConfig={"filters": [year_filter("p4")]})
    p.slicer("s_year", 860, "DimDate.year", "Year", w=160)
    p.slicer("s_cat", 1030, "fact_category.category", "Category (heatmap, top 5)", w=238)
    p.visual("combo", "lineClusteredColumnComboChart", 16, 74, 1252, 260,
             {"Category": ["DimDate.year_month"], "Y": [("[SIP Inflow (Cr)]", "SIP inflow (\u20b9 Cr)")],
              "Y2": [("[Nifty 50 (Month End)]", "Nifty 50 (supplied dataset)")]},
             title="SIP inflow (columns, left) and Nifty 50 from the supplied dataset (line, right)",
             sort=("DimDate.year_month", "Ascending"),
             objects={"categoryAxis": props(axisType=lit("Categorical")),
                      "valueAxis": props(show=lit(True), secShow=lit(True), secStart=lit(10000.0))})
    p.visual("heat", "pivotTable", 16, 342, 840, 360,
             {"Rows": [("fact_category.category", "Category")], "Columns": [("DimDate.year_month", "Month")],
              "Values": [("[Net Inflow (Cr)]", "Net inflow (\u20b9 Cr)")]},
             title="Category net inflow heatmap (\u20b9 Cr)", objects=heat_objects())
    p.visual("top5", "clusteredBarChart", 870, 342, 398, 360,
             {"Category": ["fact_category.category"],
              "Y": [("[Top 5 FY25 Net Inflow (Cr)]", "FY25 net inflow (\u20b9 Cr)")]},
             title="Top 5 categories, FY25 net inflow (\u20b9 Cr)",
             sort=("[Top 5 FY25 Net Inflow (Cr)]", "Descending"),
             objects={**labels_on(), "valueAxis": props(show=lit(False))})
    return p


DRILL_FILTER = hexid("filter/drill/scheme")


def page_detail():
    p = Page("detail", "NAV Detail", "Drill-through page: one scheme's NAV history.",
             visibility="HiddenInViewMode")
    p.extra["filterConfig"] = {"filters": [{
        "name": DRILL_FILTER, "field": col("dim_fund", "scheme_name"), "type": "Categorical",
        "howCreated": "Drillthrough"}]}
    p.extra["pageBinding"] = {"name": hexid("binding/detail"), "type": "Drillthrough",
                              "parameters": [{"name": hexid("param/detail"), "boundFilter": DRILL_FILTER,
                                              "fieldExpr": col("dim_fund", "scheme_name")}]}
    p.slicer("s_year", 860, "DimDate.year", "Year", w=160)
    p.slicer("s_q", 1030, "DimDate.quarter", "Quarter", w=140)
    p.add("back", 1186, 16, 82, 40, {
        "visualType": "actionButton",
        "objects": {"icon": [{"properties": {"shapeType": lit("back")}, "selector": {"id": "default"}}]},
        "visualContainerObjects": {"visualLink": props(show=lit(True), type=lit("Back"))},
    })
    p.visual("info", "tableEx", 16, 74, 1252, 100,
             {"Values": [("dim_fund.scheme_name", "Scheme"), ("dim_fund.fund_house", "Fund house"),
                         ("dim_fund.category", "Category"), ("dim_fund.sub_category", "Sub-category"),
                         ("dim_fund.plan", "Plan"), ("dim_fund.benchmark", "Benchmark"),
                         ("dim_fund.fund_manager", "Manager"), ("dim_fund.risk_category", "Risk")]},
             title="Scheme")
    for i, (m, t) in enumerate([("[3Y Return %]", "Reported 3Y return % p.a."), ("[Std Dev %]", "Reported std dev %"),
                                ("[Sharpe]", "Reported Sharpe"), ("[Max Drawdown %]", "Reported max drawdown %")]):
        p.card(f"k{i}", 16 + i * 315, 182, 307, 96, m, t, size=24)
    p.visual("nav", "lineChart", 16, 286, 620, 420, {"Category": ["DimDate.Date"], "Y": ["[NAV]"]},
             title="NAV history (\u20b9)", sort=("DimDate.Date", "Ascending"))
    p.visual("rebased", "lineChart", 652, 286, 616, 420,
             {"Category": ["DimDate.Date"],
              "Y": [("[Fund NAV (rebased 100)]", "Fund NAV"), ("[Benchmark (rebased 100)]", "Benchmark (supplied dataset)")]},
             title_measure="NAV Chart Title", sort=("DimDate.Date", "Ascending"))
    return p


THEME = {
    "name": "Bluestock",
    "dataColors": [TEAL, NAVY, SLATE, RED, "#5AA9E6", "#7FC8A9", AMBER, "#8E7DBE"],
    "background": "#FFFFFF", "foreground": NAVY, "tableAccent": TEAL,
    "good": TEAL, "neutral": AMBER, "bad": RED, "maximum": TEAL, "center": "#FFFFFF", "minimum": RED,
    "textClasses": {
        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": NAVY},
        "header": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": NAVY},
        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 30, "color": NAVY},
        "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": SLATE},
    },
}


def build_report():
    theme_file = "Bluestock.json"
    write(HERE / "bluestock_theme.json", THEME)
    write(RP / ".platform", platform("Report"))
    write(RP / "definition.pbir", {
        "$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    d = RP / "definition"
    write(d / "version.json", {"$schema": SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json",
                               "version": "2.0.0"})
    write(d / "report.json", {
        "$schema": SCHEMA + "item/report/definition/report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {
            "name": theme_file, "type": "RegisteredResources",
            "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"}}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": theme_file, "path": theme_file, "type": "CustomTheme"}]}],
    })
    write(RP / "StaticResources" / "RegisteredResources" / theme_file, THEME)
    pages = [page_overview(), page_performance(), page_investor(), page_trends(), page_detail()]
    for p in pages:
        p.write(d / "pages")
    write(d / "pages" / "pages.json", {
        "$schema": SCHEMA + "item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p.name for p in pages], "activePageName": pages[0].name})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(HERE.parent / "data" / "processed"))
    args = ap.parse_args()
    data_dir = Path(args.data_dir).resolve()
    missing = [f for f, _ in TABLES.values() if not (data_dir / f).exists()]
    if missing:
        raise SystemExit(f"Missing CSVs in {data_dir}: {missing}")
    if OUT.exists():
        shutil.rmtree(OUT)
    write(OUT / f"{NAME}.pbip", {
        "$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    write(HERE / ".gitignore", "pbip/\n")
    build_model(data_dir)
    build_report()
    print("Wrote", OUT / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
