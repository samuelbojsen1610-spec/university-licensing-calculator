import json
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from engine import (
    INDUSTRIES, MATRICES, BUYOUT, BIG, FACTORS,
    calculate, interpolate, weights, buyout, annual, exit_windfall,
)

st.set_page_config(page_title="University Licensing Calculator", page_icon="📐", layout="wide")
st.title("University Licensing Calculator")
st.caption("MODEL B1  /  FIXED BUYOUT  /  DANISH UNIVERSITY FRAMEWORK")
st.info("Unofficial assessment tool. Verify methodology and contractual conditions with the university before relying on calculations.")

def money(x):
    return f"DKK {x:,.0f}"

def reset():
    for key in list(st.session_state):
        del st.session_state[key]

def control(label, key, lo, hi, default, step, help_text=None):
    """A number field and slider that keep one another in sync."""
    def sync(source, target):
        st.session_state[target] = st.session_state[source]
    if key not in st.session_state:
        st.session_state[key] = float(default)
    if key + "_slider" not in st.session_state:
        st.session_state[key + "_slider"] = float(default)
    value = st.number_input(
        label, min_value=float(lo), max_value=float(hi), step=float(step),
        key=key, help=help_text, on_change=sync, args=(key, key + "_slider"),
    )
    st.slider(
        label, min_value=float(lo), max_value=float(hi),
        step=float(step), key=key + "_slider", label_visibility="collapsed",
        on_change=sync, args=(key + "_slider", key),
    )
    return value

with st.sidebar:
    st.header("Assessment inputs")
    st.button("Reset assessment", on_click=reset)
    industry = st.selectbox("Industry", list(INDUSTRIES), index=1)
    st.subheader("Supply & demand")
    sam = control("SAM (million DKK/year)", "sam", 0, 10000, 100, 5,
                  "Serviceable addressable market, not projected company sales.")
    cagr = control("Market CAGR (%)", "cagr", -20, 50, 10, 1)
    st.subheader("Technology maturation")
    trl = control("TRL", "trl", 1, 9, 4, 1)
    time = control("Time to market (years)", "time", 0, 20, 4, .5)
    st.subheader("Required effort")
    investment = control("Investment requirements (million DKK)", "investment", 0, 5000, 50, 1)
    barriers = control("Entry barriers (0 easy, 8 hard)", "barriers", 0, 8, 4, .5)
    st.subheader("IP position")
    coverage = control("IP coverage (1–9)", "coverage", 1, 9, 5, 1,
                       "Claims, geographic coverage, family size and remaining term.")
    strength = control("IP defensibility (1–9)", "strength", 1, 9, 5, 1,
                       "Novelty, inventive step, enforceability and freedom to operate.")
    margin = control("Product profit margin (%)", "margin", 0, 100, 65, 1)

args = dict(industry=industry, sam=sam, cagr=cagr, trl=trl, time=time,
            investment=investment, barriers=barriers, coverage=coverage,
            strength=strength, margin=margin)
result = calculate(**args)
rate = result["royalty"]
price = buyout(sam, rate)

for name, value, low, high in [
    ("SAM (royalty)", sam, 5, 2500),
    ("SAM (buyout)", sam, 25, 10000),
    ("CAGR", cagr, 2, 30),
    ("Time to market", time, 0, 8),
    ("Investment", investment, 1, 500),
]:
    if not low <= value <= high:
        st.warning(f"{name} outside the source matrix ({low}–{high}); nearest boundary used.")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Royalty", f"{rate:.2f}%")
col2.metric("Fixed buyout", money(price))
col3.metric("Buyout within 36 months", money(price * .65))
col4.metric("Maximum stacking", f"{result['stack']}%")

tab_royalty, tab_buyout, tab_fees, tab_method, tab_preview = st.tabs(
    ["Royalty calculation", "Buyout & windfalls", "Annual fees", "Matrices & methodology", "Agreement Preview"]
)

with tab_royalty:
    left, right = st.columns([1, 1])
    with left:
        st.subheader("Calculation breakdown")
        rows = [("Baseline", f"{result['base']:.2f}%")]
        rows += [(key, f"{value * .1:+.3f} pp") for key, value in result["scores"].items()]
        rows += [
            ("Profit margin multiplier", f"× {result['factor']:.2f}"),
            ("Uncapped royalty", f"{result['raw']:.3f}%"),
            ("Permitted range", f"{result['floor']}–{result['cap']}%"),
            ("Final royalty", f"{rate:.3f}%"),
        ]
        st.dataframe(pd.DataFrame(rows, columns=["Component", "Value"]),
                     hide_index=True, use_container_width=True)
        if abs(result["raw"] - rate) > 1e-8:
            st.warning("The industry-specific royalty floor or cap has been applied.")
    with right:
        st.subheader("Royalty bridge")
        changes = [value * .1 for value in result["scores"].values()]
        subtotal = result["base"] + sum(changes)
        fig = go.Figure(go.Waterfall(
            x=["Baseline", "Market", "Maturity", "Effort", "IP", "Margin", "Limits", "Final"],
            measure=["absolute"] + ["relative"] * 6 + ["total"],
            y=[result["base"]] + changes +
              [result["raw"] - subtotal, rate - result["raw"], 0],
        ))
        fig.update_layout(yaxis_title="Royalty (%)", height=350,
                          margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig, use_container_width=True)
    st.subheader("Sensitivity analysis")
    parameter = st.selectbox("Vary parameter", list(args)[1:])
    bounds = {
        "sam": (5, 2500), "cagr": (2, 30), "trl": (1, 9),
        "time": (0, 8), "investment": (1, 500), "barriers": (0, 8),
        "coverage": (1, 9), "strength": (1, 9), "margin": (0, 100),
    }
    low, high = bounds[parameter]
    xs = [low + (high - low) * i / 100 for i in range(101)]
    ys = [calculate(**(args | {parameter: x}))["royalty"] for x in xs]
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="lines",
        line_shape="hv" if parameter == "margin" else "linear",
    ))
    fig.update_layout(xaxis_title=parameter, yaxis_title="Royalty (%)", height=320)
    st.plotly_chart(fig, use_container_width=True)

with tab_buyout:
    st.subheader("Fixed IP buyout")
    st.write("The fixed price is based on the royalty rate and SAM when the agreement is signed (Table 8, page 19).")
    months = st.number_input("Months from signing to buyout", min_value=0, value=24)
    selected_price = price * (.65 if months <= 36 else 1)
    st.metric("Scenario buyout price", money(selected_price))
    st.caption("35% discount through month 36 inclusive (implementation assumption).")
    st.subheader("Windfall payments")
    valuation = st.number_input(
        "Company valuation at qualifying change of control (million DKK)",
        min_value=0.0, value=25.0,
    )
    change = st.checkbox("Qualifying change of control occurs")
    ip = st.selectbox(
        "IP value category", list(BIG), index=1,
        help="Incremental: limited impact; moderate: important component; radical: essential market-blocking IP.",
    )
    turnover = st.number_input(
        "Annual company turnover (million DKK)", min_value=0.0, value=100.0,
    )
    exit_payment = exit_windfall(valuation)
    big_payment = BIG[ip]
    a, b = st.columns(2)
    a.metric("Exit windfall if triggered", money(exit_payment))
    b.metric("Big business windfall if triggered", money(big_payment))
    st.write("Scenario windfalls:",
             money((exit_payment if change else 0) +
                   (big_payment if turnover > 250 else 0)))
    st.caption(
        "Exit requires a qualifying change of control. Big-business windfall requires "
        "annual turnover strictly above DKK 250m. Confirm exact triggers and timing "
        "in the signed agreement. Tables 9–10, page 20."
    )

with tab_fees:
    st.subheader("Technology Access Fee & royalties")
    sales = st.number_input(
        "Annual licensed net sales (DKK)", min_value=0.0,
        value=1_000_000.0, step=100_000.0,
    )
    year = st.number_input("Agreement year", min_value=0, value=3)
    fee, gross, extra, total = annual(year, sales, rate)
    a, b, c = st.columns(3)
    a.metric("TAF", money(fee))
    b.metric("Additional royalty after TAF", money(extra))
    c.metric("Total annual payment", money(total))
    st.caption(
        "Assumes active licence. TAF is credited against same-year royalty. "
        "Excludes patent expenses, sublicensing and windfalls."
    )
    st.dataframe(
        pd.DataFrame(
            [(y, *annual(y, sales, rate)) for y in range(11)],
            columns=["Year", "TAF", "Gross royalty", "Additional royalty", "Total payment"],
        ),
        hide_index=True, use_container_width=True,
    )

with tab_method:
    st.subheader("Original royalty matrices")
    pairs = [(sam, cagr), (time, trl), (investment, barriers), (strength, coverage)]
    for (name, matrix), pair in zip(MATRICES.items(), pairs):
        with st.expander(name):
            yy, xx, z = matrix
            fig = go.Figure(go.Heatmap(
                x=[str(x) for x in xx], y=[str(y) for y in yy],
                z=z, text=z, texttemplate="%{text}", colorscale="RdYlGn", zmid=0,
            ))
            for i, wi in weights(yy, pair[0]):
                for j, wj in weights(xx, pair[1]):
                    if wi * wj > 0:
                        fig.add_trace(go.Scatter(
                            x=[str(xx[j])], y=[str(yy[i])], mode="markers",
                            marker=dict(symbol="square-open", size=28,
                                        color="black", line=dict(width=2)),
                            name=f"Weight {wi * wj:.1%}",
                        ))
            fig.update_layout(height=360)
            st.plotly_chart(fig, use_container_width=True)
            st.write(f"Interpolated score: {interpolate(matrix, *pair):.4f}")
    st.subheader("Buyout matrix")
    st.caption("Table 8 — million DKK")
    st.dataframe(pd.DataFrame(BUYOUT[2], index=BUYOUT[0], columns=BUYOUT[1]))
    st.write(
        "Sources: Guide to University Standard Licensing Models A and B, "
        "tables 2, 5, 8–10; section 4.1. "
        "B1 interpreted as A1 royalty terms plus fixed buyout, excluding A2 "
        "milestones and optional equity/upfront reductions. "
        "Matrix scores × 0.1 percentage points; bilinear interpolation; "
        "boundary clamping; discrete margin brackets (100% uses last bracket); "
        "industry limits applied last. These are implementation assumptions, "
        "not an official validation."
    )

with tab_preview:
    st.header("Patent License Agreement – Model B1 Cover sheet")
    st.caption("Draft commercial preview · Not a signed agreement")
    st.warning("Use placeholders only on public deployments. Do not enter confidential invention or personal contact information.")
    with st.expander("Agreement details (optional)"):
        effective_year = st.number_input("Effective calendar year", min_value=2000, max_value=2100, value=date.today().year)
        effective_date = st.text_input("Effective date", placeholder="[Insert Date]")
        reference = st.text_input("DTU reference", placeholder="[Insert DTU Reference number]")
        invention = st.text_input("Invention title", placeholder="[Insert Invention (NoI) title]")
        patent = st.text_input("Patent application number and title", placeholder="[Insert]")
        jurisdictions = st.text_input("Additional filing jurisdictions")
        field = st.text_input("Field of use", placeholder="[Insert defined field]")
        territory = st.text_input("Territory", value="Worldwide")
    minimum = "USA and EP (validated in at least 5 EP countries at the choice of Licensee or unitary patent)."
    details = [
        ("Effective Date", effective_date or "[Insert Date]"),
        ("Invention Title and Invention Number", "DTU Ref. " + (reference or "[Insert DTU Reference number]") + "\n" + (invention or "[Insert Invention (NoI) title]")),
        ("Patent Status", "Patent Application No. and Title: " + (patent or "[Insert]") + "\nMinimum Countries: " + minimum + "\nFiling Jurisdictions: " + minimum + (" " + jurisdictions if jurisdictions else "")),
        ("Territory", territory or "Worldwide"),
        ("Field of Use", field or "[Insert defined field]"),
    ]
    schedule = "\n".join(f"{money(annual(y, 0, rate)[0])} — calendar year {effective_year + y}" + (" and onwards" if y == 5 else "") for y in range(6))
    terms = [
        ("External Patent Costs", "The Licensee shall reimburse the Licensor in respect of all External Patent Costs after the Effective Date upon receipt of invoice from the Licensor."),
        ("Up-front Payment", "DKK 0"),
        ("Royalty on Net Sales", f"{rate:.6f}".rstrip("0").rstrip(".") + "%"),
        ("Maximum stacking Royalty", f"{result['stack']}%"),
        ("Royalty on Sublicense Revenue", "15%"),
        ("Technology Access Fee", schedule),
        ("Buy Out Option exercised within 36 months from Effective Date", money(price * .65)),
        ("Buy Out Option exercised after 36 months from Effective Date", money(price)),
        ("Exit Windfall Payment", "Business Valuation at exit / Windfall Payment\n<15 MDKK — 375 KDKK\n15–35 MDKK — 750 KDKK\n>35 MDKK — 1.5 MDKK"),
        ("Big Business Windfall Payment", money(big_payment)),
    ]
    st.caption("Big Business Windfall IP category: " + ip + " (change in Buyout & windfalls). Equity omitted; upfront payment fixed at zero under the current calculator scope.")
    contacts = [
        ("Licensor Contact – General & Financial Notices", "Technical University of Denmark\nDTU Legal and Technology Transfer\nAtt.: Contract Management\nAnker Engelunds Vej 101\nDK-2800 Kongens Lyngby, Denmark\nE-mail: AOR-Patent-Financial@dtu.dk"),
        ("Licensor Contact – Invention-Related Notices", "Technical University of Denmark\nDTU Legal and Technology Transfer\nAtt.: Patent Administration\nAnker Engelunds Vej 101\nDK-2800 Kongens Lyngby, Denmark\nE-mail: patentadm@dtu.dk"),
        ("Licensee Contact – General & Financial Notices", "[Insert Spinout company name and contact details]\nAtt.: [Contact Person]\n[Street Address]\n[Postal Code, City, Country]\nE-mail: [Email Address]"),
        ("Licensee Contact – Patent-Related Notices", "Att.: [Contact Person]\nE-mail: [Email Address]"),
    ]
    from html import escape
    sections = [("Agreement Details", details), ("Financial Terms", terms), ("Notice Addresses", contacts)]
    def render_table(title, rows):
        return "<h3>" + escape(title) + "</h3><table>" + "".join(
            "<tr><th>" + escape(k) + "</th><td>" + escape(v).replace("\n", "<br>") + "</td></tr>" for k, v in rows
        ) + "</table>"
    style = """<style>.deal-sheet {font-family:Arial,sans-serif;color:#172b3b;background:#fff;padding:24px;border:1px solid #d5dce2;border-radius:6px}.deal-sheet h3{background:#e8eef3;color:#172b3b;padding:9px;margin:20px 0 0;font-size:16px}.deal-sheet table{width:100%;border-collapse:collapse;table-layout:fixed;margin:0 0 12px}.deal-sheet th,.deal-sheet td{border:1px solid #c9d2db;padding:10px;text-align:left;vertical-align:top;overflow-wrap:anywhere;font-size:14px;color:#172b3b}.deal-sheet th{width:39%;background:#f4f6f8;font-weight:600}.deal-sheet td{background:#fff}@media print{.deal-sheet{border:0;padding:0}.deal-sheet tr{break-inside:avoid}}</style>"""
    body = '<div class="deal-sheet">' + "".join(render_table(title, rows) for title, rows in sections) + "</div>"
    st.markdown(style + body, unsafe_allow_html=True)
    st.caption("Calendar year 0 is assumed to be the effective calendar year. Amounts shown to whole DKK; royalty displayed to six decimal places. Confirm final rounding and dates before contracting.")
    html_doc = '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Model B1 draft cover sheet</title>' + style + '</head><body><h1>Patent License Agreement – Model B1 Cover sheet</h1><p>Draft commercial preview — not a signed agreement</p>' + body + '<p>Unofficial calculator output. Confirm final terms, dates and rounding.</p></body></html>'
    st.download_button("Download printable cover sheet (HTML)", html_doc, file_name="model-b1-cover-sheet.html", mime="text/html")

notes = st.text_area("Optional assessment notes (avoid confidential information)")
report = dict(
    version="1.1", cover_sheet=dict(sections), date=str(date.today()), inputs=args, calculation=result,
    buyout_dkk=price, early_buyout_dkk=price * .65,
    scenario_buyout_dkk=selected_price,
    windfall=dict(
        valuation_m=valuation, change_of_control=change,
        exit_if_triggered=exit_payment, ip_category=ip,
        turnover_m=turnover, big_if_triggered=big_payment,
    ),
    annual=dict(
        year=year, sales=sales, taf=fee, gross_royalty=gross,
        additional_royalty=extra, total=total,
    ),
    notes=notes,
    method="Bilinear interpolation, boundary clamp, 0.1 pp/score, bracketed margin, industry caps; unofficial B1 interpretation",
)
st.download_button(
    "Download assessment (JSON)", json.dumps(report, indent=2),
    file_name="licensing-assessment.json", mime="application/json",
)
