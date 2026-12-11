# University Licensing Calculator

Streamlit calculator for the Danish university licensing framework, Model B1. Run with `streamlit run app.py` after `pip install -r requirements.txt`.

Includes royalty scoring, fixed buyout, windfalls, Technology Access Fees, sensitivity analysis, and assessment JSON export.

**Important:** Unofficial implementation; review the methodology and calculations against the licensed agreement before using for decisions. Matrix scoring uses 0.1 percentage points per score, with bilinear interpolation between published matrix entries and clamping outside the published ranges. This repo is public; do not commit confidential university case data.
