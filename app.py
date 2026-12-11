import json
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from engine import (
    INDUSTRIES, MATRICES, BUYOUT, BIG, FACTORS,
    calculate, interpolate, weights, buyout, annual, exit_windfall,
)

st.set_page_config(page_title="University Licensing Calculator", page_icon="📐", layout="wide", initial_sidebar_state="expanded")
st.title("University Licensing Calculator")
st.caption("MODEL B1  /  FIXED BUYOUT  /  DANISH UNIVERSITY FRAMEWORK")
st.caption("Unofficial tool · Verify final terms with the university · Use anonymised inputs only.")

def money(x):
    return f"DKK {x:,.0f}"

from uuid import uuid4
import math

DEFAULTS = dict(industry=list(INDUSTRIES)[1], sam=100., cagr=10., trl=4.,
    time=4., investment=50., barriers=4., coverage=5., strength=5., margin=65.,
    effective_year=date.today().year, effective_date="", reference="", invention="",
    patent="", jurisdictions="", field="", territory="Worldwide", ip=list(BIG)[1], notes="")
LIMITS = dict(sam=(0,10000), cagr=(-20,50), trl=(1,9), time=(0,20),
    investment=(1,500), barriers=(0,8), coverage=(1,9), strength=(1,9),
    margin=(0,100), effective_year=(2000,2100))

def snapshot():
    return {k: st.session_state.get(k, v) for k,v in DEFAULTS.items()}

def restore(values):
    for k,v in values.items():
        st.session_state[k] = v
        if k in LIMITS and k != "effective_year":
            st.session_state[k+"_slider"] = v

def save_active():
    st.session_state.cases[st.session_state.active_case]["values"] = snapshot()

def new_case(name, values):
    key = uuid4().hex
    st.session_state.cases[key] = {"name": name, "values": dict(values)}
    st.session_state.active_case = key
    st.session_state.case_picker = key
    st.session_state.case_name = name
    restore(values)

def switch_case(picker_key):
    save_active()
    key = st.session_state[picker_key]
    st.session_state.active_case = key
    st.session_state.case_name = st.session_state.cases[key]["name"]
    restore(st.session_state.cases[key]["values"])

def add_case():
    save_active()
    name = st.session_state.get("new_case_name", "").strip()
    new_case(name or "Untitled assessment", DEFAULTS)
    st.session_state.new_case_name = ""

def duplicate_case():
    save_active()
    current = st.session_state.cases[st.session_state.active_case]
    new_case(current["name"] + " (copy)", current["values"])

def rename_case():
    name = st.session_state.case_name.strip()
    if name:
        st.session_state.cases[st.session_state.active_case]["name"] = name

def delete_case():
    del st.session_state.cases[st.session_state.active_case]
    if not st.session_state.cases:
        new_case("Untitled assessment", DEFAULTS)
    else:
        key = next(iter(st.session_state.cases))
        st.session_state.active_case = key
        st.session_state.case_picker = key
        st.session_state.case_name = st.session_state.cases[key]["name"]
        restore(st.session_state.cases[key]["values"])

def reset():
    restore(DEFAULTS)

def import_library():
    try:
        upload = st.session_state.library_upload
        if upload is None or upload.size > 2_000_000:
            raise ValueError("Select a JSON library under 2 MB.")
        data = json.loads(upload.getvalue())
        if data["format"] != "licensing-case-library-v1":
            raise ValueError("Unsupported library format.")
        entries = data["cases"]
        if not isinstance(entries, list) or not 1 <= len(entries) <= 200:
            raise ValueError("Library must contain 1–200 cases.")
        validated = []
        for entry in entries:
            name = entry["name"]
            if not isinstance(name, str) or not name.strip() or len(name)>200:
                raise ValueError("Invalid case name.")
            values = dict(DEFAULTS)
            for k,v in entry["values"].items():
                if k not in DEFAULTS:
                    continue
                if k in LIMITS:
                    lo,hi = LIMITS[k]
                    if type(v) not in (int,float) or not math.isfinite(v) or not lo <= v <= hi:
                        raise ValueError("Invalid value for " + k)
                    v = int(v) if k=="effective_year" else float(v)
                elif not isinstance(v,str) or len(v)>20000:
                    raise ValueError("Invalid text for " + k)
                if k=="industry" and v not in INDUSTRIES or k=="ip" and v not in BIG:
                    raise ValueError("Invalid category.")
                values[k]=v
            validated.append((name,values))
        save_active()
        for name,values in validated:
            new_case(name,values)
        st.session_state.library_message = f"Imported {len(validated)} cases; existing cases retained."
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        st.session_state.library_message = "Import failed: " + str(exc)

if "cases" not in st.session_state:
    st.session_state.cases = {}
    new_case("Untitled assessment", snapshot())

with st.sidebar:
    st.header("Case Manager")
    case_keys = list(st.session_state.cases)
    picker_key = "case_picker_" + "_".join(case_keys)
    st.selectbox("Active case", case_keys, index=case_keys.index(st.session_state.active_case), key=picker_key,
        format_func=lambda k: st.session_state.cases[k]["name"], on_change=switch_case, args=(picker_key,))
    st.text_input("Current case name", key="case_name", max_chars=200, on_change=rename_case,
                  help="Use an anonymised reference. Press Enter to rename.")
    with st.expander("Create a new case"):
        st.text_input("New case name", key="new_case_name", max_chars=200, placeholder="e.g. Case 105 – Initial assessment")
        st.button("Create case", on_click=add_case, type="primary", use_container_width=True)
    st.button("Duplicate current case", on_click=duplicate_case, use_container_width=True)
    with st.expander("Delete active case"):
        st.button("Confirm delete", on_click=delete_case)
    st.caption(f"{len(st.session_state.cases)} case(s) · Edits saved in this session only.")
    library_slot = st.empty()
    st.caption("Download your library before closing or refreshing.")
    with st.expander("Import case library"):
        st.file_uploader("JSON library", type=["json"], key="library_upload")
        st.button("Import and merge", on_click=import_library)
        if "library_message" in st.session_state:
            st.write(st.session_state.library_message)
    st.divider()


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
    with st.expander("Reset current assessment"):
        st.caption("Resets inputs, agreement details and notes for this case only.")
        st.button("Confirm reset", on_click=reset)
    industry = st.selectbox("Industry", list(INDUSTRIES), key="industry")
    st.subheader("Supply & demand")
    sam = control("SAM (million DKK/year)", "sam", 0, 10000, 100, 5,
                  "Serviceable addressable market, not projected company sales.")
    cagr = control("Market CAGR (%)", "cagr", -20, 50, 10, 1)
    st.subheader("Technology maturation")
    trl = control("TRL", "trl", 1, 9, 4, 1)
    time = control("Time to market (years)", "time", 0, 20, 4, .5)
    st.subheader("Required effort")
    investment = control("Investment requirements (million DKK)", "investment", 1, 500, 50, 1)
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

active_name = st.session_state.cases[st.session_state.active_case]["name"]
st.subheader(active_name)
st.caption(f"{industry} · Active assessment")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Royalty on net sales", f"{rate:.3f}%")
col2.metric("Buyout after 36 months", money(price))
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
    parameter_labels = dict(sam="Addressable market (SAM)", cagr="Market growth (CAGR)", trl="Technology readiness (TRL)", time="Time to market", investment="Required investment", barriers="Entry barriers", coverage="IP coverage", strength="IP defensibility", margin="Profit margin")
    parameter = st.selectbox("Vary parameter", list(args)[1:], format_func=lambda k: parameter_labels[k])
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
    fig.update_layout(xaxis_title=parameter_labels[parameter], yaxis_title="Royalty (%)", height=320)
    st.plotly_chart(fig, use_container_width=True)

exit_schedule = [("Below 15 MDKK", exit_windfall(0)), ("15–35 MDKK", exit_windfall(15)), ("Above 35 MDKK", exit_windfall(36))]
taf_schedule = [(str(y) if y < 5 else "5 onwards", annual(y, 0, rate)[0]) for y in range(6)]

with tab_buyout:
    st.subheader("Fixed IP buyout")
    st.write("The fixed price is based on the royalty rate and SAM when the agreement is signed (Table 8, page 19).")
    a, b = st.columns(2)
    a.metric("Within 36 months", money(price * .65))
    b.metric("After 36 months", money(price))
    st.caption("35% discount through month 36 inclusive (implementation assumption).")
    st.subheader("Exit Windfall Payment")
    st.dataframe(pd.DataFrame([(label, money(amount)) for label, amount in exit_schedule],
        columns=["Business valuation at exit", "Windfall payment"]), hide_index=True, use_container_width=True)
    st.caption("Payable upon a qualifying change of control; confirm contractual triggers.")
    st.subheader("Big Business Windfall Payment")
    st.dataframe(pd.DataFrame([(label, money(amount)) for label, amount in BIG.items()],
        columns=["IP value category", "Windfall payment"]), hide_index=True, use_container_width=True)
    st.caption("Annual turnover strictly above DKK 250m; confirm exact triggers and timing in the signed agreement. Tables 9–10, page 20.")

with tab_fees:
    st.subheader("Technology Access Fee")
    st.dataframe(pd.DataFrame([(label, money(amount)) for label, amount in taf_schedule],
        columns=["Calendar year relative to effective year (year 0)", "Annual TAF"]), hide_index=True, use_container_width=True)
    st.caption("TAF is credited against same-year royalty under the active licence.")

with tab_method:
    st.subheader("Royalty Rate Tool")
    st.caption("Guideline layout · Page 14 · Black ring = current case position; outlined cells = interpolation contributors.")
    def guideline_matrix(name, matrix, pair, x_title, y_title, reverse_y=False, reverse_x=False):
        yy, xx, z = matrix
        yi = list(range(len(yy)))
        xi = list(range(len(xx)))
        if reverse_y:
            yi.reverse()
        if reverse_x:
            xi.reverse()
        rows = [[z[i][j] for j in xi] for i in yi]
        yw, xw = weights(yy, pair[0]), weights(xx, pair[1])
        cy = sum(yi.index(i)*w for i,w in yw)
        cx = sum(xi.index(j)*w for j,w in xw)
        fig = go.Figure(go.Heatmap(
            x=list(range(len(xi))), y=list(range(len(yi))),
            z=[[(-1 if v<0 else 1 if v>0 else 0) for v in row] for row in rows],
            zmin=-1, zmax=1, showscale=False,
            colorscale=[[0,"#f8c5c8"],[.25,"#f8c5c8"],[.25,"#ffeb99"],[.75,"#ffeb99"],[.75,"#c5edc9"],[1,"#c5edc9"]],
            customdata=rows, hovertemplate="Matrix score: %{customdata}<extra></extra>",
        ))
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                fig.add_annotation(x=j,y=i,text=str(v),showarrow=False,
                    font=dict(size=12,color="#a52832" if v<0 else "#287238" if v>0 else "#946200"))
        for i,wi in yw:
            for j,wj in xw:
                if wi*wj>0:
                    x,y=xi.index(j),yi.index(i)
                    fig.add_shape(type="rect",x0=x-.47,x1=x+.47,y0=y-.47,y1=y+.47,
                        line=dict(color="#34465a",width=1.5,dash="dot"))
        fig.add_trace(go.Scatter(x=[cx],y=[cy],mode="markers",
            marker=dict(symbol="circle-open",size=25,color="#111827",line=dict(width=3)),
            showlegend=False,hovertemplate="Current case<extra></extra>"))
        fig.update_layout(height=310, margin=dict(l=12,r=12,t=65,b=12),
            paper_bgcolor="#555555",plot_bgcolor="#ffffff",font=dict(color="white",size=11),
            title=dict(text=name,x=.03,font=dict(size=15,color="white")),
            xaxis=dict(side="top",title=dict(text=x_title,font=dict(size=11)),tickmode="array",
                tickvals=list(range(len(xi))),ticktext=[str(xx[j]) for j in xi],range=[-.5,len(xi)-.5],fixedrange=True),
            yaxis=dict(title=dict(text=y_title,font=dict(size=11)),tickmode="array",
                tickvals=list(range(len(yi))),ticktext=[str(yy[i]) for i in yi],range=[len(yi)-.5,-.5],fixedrange=True))
        st.plotly_chart(fig,use_container_width=True,config={"displayModeBar":False})
        st.caption(f"Case inputs: {pair[0]:g} / {pair[1]:g} · Interpolated score: {interpolate(matrix,*pair):+.2f}")
    matrices=list(MATRICES.values())
    left,right=st.columns(2)
    with left:
        guideline_matrix("a.) Supply and demand",matrices[0],(sam,cagr),"Market CAGR (%)","SAM (MDKK)")
        guideline_matrix("b.) Technology maturity",matrices[1],(time,trl),"TRL – Technology Readiness Level","Time to market (years)",reverse_y=True)
    with right:
        guideline_matrix("c.) Required efforts",matrices[2],(investment,barriers),"Entry barriers – challenge level","Investment (MDKK)",reverse_y=True,reverse_x=True)
        guideline_matrix("d.) IP position",matrices[3],(strength,coverage),"IP coverage (key enabling technology)","IP defendability & strength")
    st.caption("Inputs outside the matrix are marked at the nearest boundary, consistent with the calculation method.")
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
        effective_year = st.number_input("Effective calendar year", min_value=2000, max_value=2100, key="effective_year")
        effective_date = st.text_input("Effective date", key="effective_date", placeholder="[Insert Date]")
        reference = st.text_input("DTU reference", key="reference", placeholder="[Insert DTU Reference number]")
        invention = st.text_input("Invention title", key="invention", placeholder="[Insert Invention (NoI) title]")
        patent = st.text_input("Patent application number and title", key="patent", placeholder="[Insert]")
        jurisdictions = st.text_input("Additional filing jurisdictions", key="jurisdictions")
        field = st.text_input("Field of use", key="field", placeholder="[Insert defined field]")
        territory = st.text_input("Territory", key="territory")
    ip = st.selectbox("Big Business Windfall IP value category", list(BIG), key="ip",
        help="Select the contractual category for the cover sheet, not a future turnover scenario.")
    big_payment = BIG[ip]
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
    st.caption("Big Business Windfall IP category: " + ip + " (selected above). Equity omitted; upfront payment fixed at zero under the current calculator scope.")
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
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape as xml_escape

    def cover_sheet_pdf(sections):
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=42, rightMargin=42,
                                topMargin=42, bottomMargin=42,
                                title="Patent License Agreement - Model B1 Cover sheet")
        styles = getSampleStyleSheet()
        cell = ParagraphStyle("DealCell", fontName="Helvetica", fontSize=9, leading=12,
                              textColor=colors.HexColor("#172b3b"), splitLongWords=True)
        label = ParagraphStyle("DealLabel", parent=cell, fontName="Helvetica-Bold")
        heading = ParagraphStyle("DealHeading", parent=label, fontSize=11, leading=15)
        def p(value, style):
            return Paragraph(xml_escape(str(value)).replace("\n", "<br/>"), style)
        story = [Paragraph("Patent License Agreement", styles["Title"]),
                 Paragraph("Model B1 Cover sheet", styles["Heading2"]),
                 p("Draft commercial preview - not a signed agreement", cell), Spacer(1, 12)]
        for title, rows in sections:
            data = [[p(title, heading), ""]] + [[p(k, label), p(v, cell)] for k, v in rows]
            table = Table(data, colWidths=[doc.width * .39, doc.width * .61],
                          repeatRows=1, splitByRow=1, splitInRow=1)
            table.setStyle(TableStyle([
                ("SPAN", (0, 0), (1, 0)),
                ("BACKGROUND", (0, 0), (1, 0), colors.HexColor("#e8eef3")),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#f4f6f8")),
                ("GRID", (0, 0), (-1, -1), .5, colors.HexColor("#c9d2db")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.extend([table, Spacer(1, 12)])
        story.append(p("Unofficial calculator output. Confirm final terms, dates and rounding.", cell))
        def footer(canvas, doc):
            canvas.saveState()
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(colors.HexColor("#526577"))
            canvas.drawString(42, 23, "Model B1 | Draft commercial preview")
            canvas.drawRightString(A4[0] - 42, 23, f"Page {doc.page}")
            canvas.restoreState()
        doc.build(story, onFirstPage=footer, onLaterPages=footer)
        return buffer.getvalue()

    import re
    file_stem = re.sub(r"[^a-zA-Z0-9_-]+", "-", active_name).strip("-")[:80] or "assessment"
    pdf_col, html_col = st.columns(2)
    pdf_col.download_button("Download cover sheet (PDF)", cover_sheet_pdf(sections),
                       file_name=file_stem+"-cover-sheet.pdf", mime="application/pdf", type="primary", use_container_width=True)
    html_col.download_button("Download cover sheet (HTML)", html_doc, file_name=file_stem+"-cover-sheet.html", mime="text/html", use_container_width=True)

notes = st.text_area("Optional assessment notes (avoid confidential information)", key="notes")
report = dict(
    version="1.6", case_name=active_name, cover_sheet=dict(sections), date=str(date.today()), inputs=args, calculation=result,
    buyout_dkk=price, early_buyout_dkk=price * .65,
    windfall=dict(exit_schedule_dkk=dict(exit_schedule), ip_category=ip,
                  big_business_schedule_dkk=BIG, selected_big_business_dkk=big_payment),
    taf_schedule_dkk=dict(taf_schedule),
    notes=notes,
    method="Bilinear interpolation, boundary clamp, 0.1 pp/score, bracketed margin, industry caps; unofficial B1 interpretation",
)
st.download_button(
    "Download assessment (JSON)", json.dumps(report, indent=2),
    file_name=file_stem+"-assessment.json", mime="application/json",
)

save_active()
with st.sidebar:
    library_slot.download_button("Download case library (JSON)",
        json.dumps({"format":"licensing-case-library-v1", "cases":list(st.session_state.cases.values())}, indent=2, allow_nan=False),
        file_name="licensing-case-library.json", mime="application/json", use_container_width=True)
    with st.expander("Saved case overview"):
        overview = []
        for case in st.session_state.cases.values():
            values = case["values"]
            inputs = {k: values[k] for k in args}
            royalty = calculate(**inputs)["royalty"]
            overview.append({"Case":case["name"], "Royalty":f"{royalty:.3f}%",
                "Buyout after 36 months":money(buyout(inputs["sam"],royalty))})
        st.dataframe(pd.DataFrame(overview), hide_index=True)
