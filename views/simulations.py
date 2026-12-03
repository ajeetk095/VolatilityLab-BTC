"""Simulations: model-based price scenarios from live market data (or an uploaded price file)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from volatilitylab import config, quant, services
from volatilitylab.assistant import PageContext
from volatilitylab.data import DataError, parse_uploaded_csv
from volatilitylab.formatting import pct, usd
from volatilitylab.ui import charts, components as ui

FIT_WINDOWS = {"1 year": 1, "2 years": 2, "3 years": 3, "5 years": 5}

ui.page_header("Simulations", "Generate price scenarios from live market data with a GJR-GARCH Student-t volatility model. Bitcoin is the default.")
assistant_slot = st.container()

universe = services.universe()

with st.expander("Use your own price file instead (optional)"):
    st.caption("CSV with a date column and a Close, Adj Close or Price column. Up to 5 MB. Clear the file to return to live data.")
    upload = st.file_uploader("Price file", type=["csv"], key="sim_upload", label_visibility="collapsed")

with st.form("sim_form"):
    c1, c2 = st.columns([2, 1])
    with c1:
        asset = ui.asset_picker(universe, "sim_asset")
    with c2:
        fit_label = st.selectbox("History used to fit the model", list(FIT_WINDOWS), index=1, key="sim_years")
    c3, c4, c5 = st.columns(3)
    horizon = c3.slider("Horizon (days)", 7, config.MAX_HORIZON_DAYS, 30, key="sim_horizon")
    paths = c4.select_slider("Simulated paths", options=[500, 1000, 2000, 5000], value=2000, key="sim_paths")
    model = c5.selectbox("Model", list(quant.MODELS), index=0, key="sim_model")
    anchor = st.toggle("Start from the live price", value=True, key="sim_anchor", help="Replaces today's partial daily close with the latest live quote.")
    run = st.form_submit_button("Run simulation", type="primary")

if run or "sim_params" not in st.session_state:
    st.session_state["sim_params"] = {"years": FIT_WINDOWS[fit_label], "horizon": int(horizon), "paths": int(paths), "model": model, "anchor": bool(anchor)}
params = st.session_state["sim_params"]

ctx = PageContext("Simulations", asset.label, notes="The user is viewing simulated price scenarios (fan chart, end-price distribution, scenario table, model parameters).",
                  suggestions=["How do I read the fan chart?", "What is the chance of loss?", "What does persistence mean?"])
try:
    if upload is not None:
        close = parse_uploaded_csv(upload.getvalue())
        source, label, anchored = f"Uploaded file · {upload.name}", "your uploaded data", False
        quote = None
    else:
        hist = services.history(asset, params["years"])
        close, source, label = hist.close, hist.source, asset.label
        quote = services.quote(asset) if params["anchor"] else None
        close, anchored = services.anchored(close, quote)
    if len(close) < config.MIN_OBSERVATIONS:
        raise DataError(f"Only {len(close)} daily prices are available; at least {config.MIN_OBSERVATIONS} are needed. Try a longer history or another asset.")
    with st.spinner("Fitting the model and simulating…"):
        res = services.run_simulation(close, params["horizon"], params["paths"], params["model"])
except DataError as exc:
    ui.data_error(str(exc), "sim_retry")
    ui.assistant_pane(assistant_slot, ctx)
    ui.disclaimer()
    st.stop()
except ValueError as exc:
    st.error(f"The simulation could not be completed: {exc}")
    ui.assistant_pane(assistant_slot, ctx)
    ui.disclaimer()
    st.stop()

q = res.quantiles[:, -1]
start = res.start_price
anchor_note = f"anchored on the live price at {quote.updated_at:%H:%M UTC}" if (anchored and quote and quote.updated_at) else ("anchored on the live price" if anchored else "latest daily close")
st.caption(f"{label} · {source} · {len(close):,} daily prices · start {usd(start)} ({anchor_note}) · {res.paths:,} paths over {res.horizon} days")
if res.fallback_reason:
    st.warning(res.fallback_reason)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Starting price", usd(start))
m2.metric("Median outcome", usd(float(q[2])), pct(float(q[2]) / start - 1, 1, True), help="Half of the simulated paths end above this price and half below.")
m3.metric("Middle 90% range", f"{usd(float(q[0]))} to {usd(float(q[4]))}", help="5th to 95th percentile of simulated end prices.")
m4.metric("Chance of ending lower", pct(res.prob_loss, 0), help="Share of simulated paths ending below the start price. A property of the model, not a real-world probability.")
n1, n2, n3, n4 = st.columns(4)
n1.metric(f"{res.horizon}-day 95% VaR", pct(res.var95_h), help="Loss exceeded in only 5% of simulated paths.")
n2.metric(f"{res.horizon}-day 95% expected shortfall", pct(res.es95_h), help="Average loss across the worst 5% of simulated paths.")
n3.metric("Chance of falling 20% or more", pct(res.prob_drop_20, 1))
n4.metric("Chance of rising 20% or more", pct(res.prob_gain_20, 1))

tab_fan, tab_dist, tab_table, tab_model = st.tabs(["Scenario fan", "End-price distribution", "Scenario table", "Model details"])
with tab_fan:
    ui.plot(charts.fan_chart(res.quantiles, start, res.sample_paths), "sim_fan")
    st.caption("The line is the median scenario. Shaded bands hold the middle 50% and 90% of simulated paths; faint lines are individual paths.")
with tab_dist:
    ui.plot(charts.terminal_hist(res.terminal_prices, start, q), "sim_hist")
with tab_table:
    names = ["Stress (5th percentile)", "Cautious (25th)", "Median", "Optimistic (75th)", "Strong (95th)"]
    table = pd.DataFrame({
        "Scenario": names, "End price": [usd(float(p)) for p in q],
        "Change": [pct(float(p) / start - 1, 1, True) for p in q],
        "$10,000 becomes": [usd(float(10000 * p / start)) for p in q],
    })
    st.dataframe(table, hide_index=True)
    export = pd.DataFrame({"percentile": [5, 25, 50, 75, 95], "end_price": q, "change": q / start - 1})
    st.download_button("Download scenarios (CSV)", export.to_csv(index=False), file_name=f"{asset.symbol}_scenarios.csv", mime="text/csv")
with tab_model:
    st.markdown(f"**Model used:** {res.model}")
    if res.fit:
        fit = res.fit
        lr_vol = fit.long_run_daily_vol_pct / 100 * np.sqrt(365)
        pt = pd.DataFrame({
            "Parameter": ["Baseline variance (omega)", "Reaction to shocks (alpha)", "Extra reaction to falls (gamma)", "Memory of past volatility (beta)", "Tail thickness (nu, degrees of freedom)", "Persistence (alpha + gamma/2 + beta)", "Long-run annualised volatility"],
            "Value": [f"{fit.omega:.4f}", f"{fit.alpha:.3f}", f"{fit.gamma:.3f}", f"{fit.beta:.3f}", f"{fit.nu:.2f}", f"{fit.persistence:.3f}", pct(float(lr_vol)) if np.isfinite(lr_vol) else "n/a"],
        })
        st.dataframe(pt, hide_index=True)
        st.caption("Persistence close to 1 means volatility shocks fade slowly. A small nu means fat tails: extreme days are more likely than a bell curve implies.")
    else:
        st.write("The historical bootstrap re-draws past daily returns at random. It keeps real fat tails but assumes volatility does not cluster.")
    st.markdown("**Assumptions.** Zero average drift, returns fitted on the most recent "
                f"{min(config.MAX_FIT_OBSERVATIONS, len(close) - 1):,} days, no news or regime shifts. Ranges are scenarios, not forecasts.")

ui.disclaimer()
ctx.facts = {
    "Start price": usd(start), "Horizon": f"{res.horizon} days", "Paths": f"{res.paths:,}", "Model": res.model,
    "Median end price": f"{usd(float(q[2]))} ({pct(float(q[2]) / start - 1, 1, True)})", "Middle 90% range": f"{usd(float(q[0]))} to {usd(float(q[4]))}",
    "Chance of ending lower": pct(res.prob_loss, 0), f"{res.horizon}-day 95% VaR": pct(res.var95_h), "Chance of falling 20%+": pct(res.prob_drop_20, 1),
}
if res.fit:
    ctx.facts["Persistence"] = f"{res.fit.persistence:.3f}"
    ctx.facts["Tail thickness (nu)"] = f"{res.fit.nu:.2f}"
ui.assistant_pane(assistant_slot, ctx)
