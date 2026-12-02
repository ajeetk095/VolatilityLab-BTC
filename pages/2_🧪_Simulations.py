"""Interactive live-market scenario simulator."""
from datetime import date, timedelta
import plotly.graph_objects as go
import streamlit as st
from analytics import load_close, uploaded_close, simulate, get_insights
from ui import apply_theme, render_sidebar, page_header, set_context, render_chatbot

st.set_page_config(page_title="Simulations | VolatilityLab", page_icon="🧪", layout="wide")
apply_theme()
render_sidebar("Simulations")
page_header("02 / SCENARIO STUDIO", "Simulations", "Select a live market date range, refresh prices, then run an interactive scenario model. Market data is daily and may be delayed.")
with st.sidebar:
    st.markdown("### Simulation controls")
    ticker = st.text_input("Yahoo Finance ticker", "BTC-USD", key="sim_ticker").strip().upper()
    asset = st.selectbox("Asset type", ["Cryptocurrency", "Other digital asset / token"])
    country = st.selectbox("Country / regulatory context", ["Global / decentralized", "United States", "United Kingdom", "European Union", "India", "Other"])
    market = st.selectbox("Market context", ["Spot", "Exchange-traded product", "Custom / research"])
    source = st.radio("Input data", ["Live market data", "Upload tested CSV"])
    default_end = date.today()
    selected_range = st.date_input("Market data date range", value=(default_end - timedelta(days=365 * 2), default_end), max_value=default_end, key="sim_date_range") if source == "Live market data" else None
    horizon = st.slider("Scenario horizon (days)", 7, 180, 30)
    npaths = st.select_slider("Number of simulated paths", options=[250, 500, 1000, 2000], value=1000)
    upload = st.file_uploader("Upload CSV: date + Close", type=["csv"]) if source == "Upload tested CSV" else None

if source == "Upload tested CSV" and upload is None:
    st.info("Upload a CSV to continue. Required: a date/time column and Close, Adj Close, or Price column.")
    set_context("Simulation studio. Upload historical price data or choose live Yahoo Finance daily data, configure model horizon and simulation paths, and press Run simulation.")
    render_chatbot()
    st.stop()

button_col, status_col = st.columns([1, 2])
with button_col:
    run_clicked = st.button("▶ Run simulation", type="primary", use_container_width=True)
with status_col:
    refresh_clicked = st.button("↻ Refresh live data", use_container_width=True, disabled=(source != "Live market data"))
if refresh_clicked:
    load_close.clear()
    st.session_state.pop("simulation_result", None)
    st.rerun()

try:
    if source == "Upload tested CSV":
        close = uploaded_close(upload)
        label = f"Uploaded data · {upload.name}"
        range_label = f"{close.index[0].date()}—{close.index[-1].date()}" if len(close) else "empty"
    else:
        if not isinstance(selected_range, (tuple, list)) or len(selected_range) != 2:
            raise ValueError("Choose both a start and end date for the market data range.")
        start, end = selected_range
        if start >= end:
            raise ValueError("The start date must be earlier than the end date.")
        close = load_close(ticker, start, end)
        label = f"Yahoo Finance · {ticker}"
        range_label = f"{start}—{end}"
    if len(close) < 100:
        raise ValueError(f"Only {len(close)} valid observations found; at least 100 are needed. Extend the date range.")
    insights = get_insights(close)
    signature = (source, ticker, str(close.index[0]), str(close.index[-1]), horizon, npaths)
    st.caption(f"{label} · context: {asset} / {country} / {market} · selected range {range_label} · {len(close):,} observations · daily close")
    st.caption(f"Data refreshed from cache/provider when needed. Latest observation: {close.index[-1].date()}.")
    if run_clicked or st.session_state.get("simulation_signature") != signature:
        if run_clicked or "simulation_result" not in st.session_state:
            with st.spinner("Fitting the selected model and generating scenario paths…"):
                st.session_state.simulation_result = simulate(close, horizon, npaths)
                st.session_state.simulation_signature = signature
        elif st.session_state.get("simulation_signature") != signature:
            st.info("Controls or dates changed. Select **Run simulation** to calculate results for these settings.")
    result = st.session_state.get("simulation_result")
    if result is None:
        st.info("Select **Run simulation** to generate scenarios from the loaded market data.")
    else:
        set_context(f"Simulation for {ticker}; source {label}; period {range_label}; {len(close)} daily observations. Latest price {insights['price']:.4f}, annualized realized volatility {insights['annual_vol']:.2%}; asset {asset}; context {country}/{market}; model {result['model']}.")
        a, b, c = st.columns(3)
        a.metric("Latest observed close", f"${insights['price']:,.2f}", f"{insights['change']:+.2%}")
        b.metric("Annualized realized volatility", f"{insights['annual_vol']:.1%}", insights["regime"])
        c.metric("Scenario model", result["model"])
        q = result["quantiles"]
        steps = list(range(1, horizon + 1))
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=steps, y=q[4], line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=steps, y=q[0], fill="tonexty", fillcolor="rgba(104,177,255,.13)", line=dict(width=0), name="5th–95th percentile band"))
        fig.add_trace(go.Scatter(x=steps, y=q[3], line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=steps, y=q[1], fill="tonexty", fillcolor="rgba(164,245,197,.18)", line=dict(width=0), name="25th–75th percentile band"))
        fig.add_trace(go.Scatter(x=steps, y=q[2], name="Median scenario", line=dict(color="#a4f5c5", width=2.5)))
        fig.add_hline(y=insights["price"], line_dash="dash", line_color="#94a39e", annotation_text="Latest close")
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=430, margin=dict(l=10, r=10, t=24, b=10), xaxis_title="Days ahead", yaxis_title="Scenario price", legend=dict(orientation="h", y=1.1))
        st.plotly_chart(fig, use_container_width=True)
        names = ["Stress · 5th percentile", "Lower · 25th percentile", "Median scenario", "Upper · 75th percentile", "Upside · 95th percentile"]
        end_prices = q[:, -1]
        st.dataframe({"Scenario": names, "End price": end_prices.round(2), "Change from current": (end_prices / insights["price"] - 1).round(3), "Illustrative $10,000 value": (10000 * end_prices / insights["price"]).round(2)}, use_container_width=True, hide_index=True)
        c1, c2 = st.columns(2)
        c1.metric("One-day historical VaR · 95%", f"{result['var95']:.2%}")
        c2.metric("One-day historical expected shortfall · 99%", f"{result['es99']:.2%}")
        st.info(f"In these simulated paths, {result['prob_below']:.0%} end below the starting price. This is a property of the chosen model/sample, not a real-world probability. Scenario paths are illustrative and are not forecasts.")
        st.caption("The model attempts GJR-GARCH with Student-t errors and falls back to historical bootstrap if model fitting fails. Yahoo Finance data availability and delay are outside this app's control.")
except Exception as exc:
    st.error(f"Simulation could not be completed: {exc}")
    set_context(f"Simulation page encountered a data or calculation issue: {exc}")
render_chatbot()
