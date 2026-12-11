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

tab_royalty, tab_buyout, tab_fees, tab_method = st.tabs(
    ["Royalty calculation", "Buyout & windfalls", "Annual fees", "Matrices & methodology"]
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

notes = st.text_area("Optional assessment notes (avoid confidential information)")
report = dict(
    version="1.0", date=str(date.today()), inputs=args, calculation=result,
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
