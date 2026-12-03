"""Analysis: statistical diagnostics behind the risk numbers (distribution, clustering, outliers, stationarity, tail risk)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from volatilitylab import quant, services, stats
from volatilitylab.assistant import PageContext
from volatilitylab.data import DataError
from volatilitylab.formatting import pct, pvalue, usd
from volatilitylab.ui import charts, components as ui

WINDOWS = {"1Y": 1, "2Y": 2, "3Y": 3, "5Y": 5}

ui.page_header("Analysis", "The statistics behind the risk numbers: how returns are distributed, whether volatility clusters, and how much tail risk there is.")
assistant_slot = st.container()

universe = services.universe()
left, right = st.columns([2, 1])
with left:
    asset = ui.asset_picker(universe, "ana_asset")
with right:
    window = st.radio("History", list(WINDOWS), index=2, horizontal=True, key="ana_window")
if asset.note:
    st.caption(asset.note)

ctx = PageContext("Analysis", asset.label, notes="The user is viewing statistical diagnostics: skewness, kurtosis, ARCH-LM, outlier study, ADF/KPSS stationarity and VaR comparison.",
                  suggestions=["What do skewness and kurtosis tell me?", "What is ARCH-LM?", "Why use returns, not prices?"])
try:
    hist = services.history(asset, WINDOWS[window])
    close = hist.close
    if len(close) < 120:
        raise DataError("At least 120 daily prices are needed for these tests. Choose a longer window or another asset.")
    ins = quant.get_insights(close)
    returns = ins.returns
    dist = stats.distribution_summary(returns)
    lm_stat, lm_p = stats.arch_lm(returns, 10)
    lb_stat, lb_p = stats.ljung_box(returns**2, 10)
    outl = stats.outlier_sensitivity(returns, ins.ann_factor, 20)
    st_price = stats.stationarity(close)
    st_ret = stats.stationarity(returns)
    vt = stats.var_table(returns)
except DataError as exc:
    ui.data_error(str(exc), "ana_retry")
    ui.assistant_pane(assistant_slot, ctx)
    ui.disclaimer()
    st.stop()
except ValueError as exc:
    st.error(f"The analysis could not be completed: {exc}")
    ui.assistant_pane(assistant_slot, ctx)
    ui.disclaimer()
    st.stop()

tab_dist, tab_clu, tab_out, tab_stat, tab_tail, tab_use = st.tabs(["Distribution", "Volatility clustering", "Outliers", "Stationarity", "Tail risk", "How to use"])

with tab_dist:
    k1, k2, k3 = st.columns(3)
    k1.metric("Skewness", f"{dist.skew:+.2f}", help="Negative: the left tail (big losses) is longer than the right tail (big gains).")
    k2.metric("Excess kurtosis", f"{dist.excess_kurtosis:.1f}", help="0 for a normal distribution. Higher means more extreme days than a bell curve predicts.")
    k3.metric("Jarque-Bera p-value", pvalue(dist.jb_p), help="Below 0.05 rejects the idea that returns are normally distributed.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Daily returns vs a normal curve**")
        ui.plot(charts.returns_hist(returns, None, normal=True), "ana_hist")
    with c2:
        st.markdown("**Normal quantile plot**")
        ui.plot(charts.qq_chart(returns), "ana_qq")
    tail_word = "longer left tail (large losses more likely than large gains)" if dist.skew < 0 else "longer right tail (large gains more likely than large losses)"
    normal_bench = stats.distribution_summary(stats.normal_benchmark(returns))
    st.write(f"{asset.name}'s returns have a {tail_word}, and an excess kurtosis of {dist.excess_kurtosis:.1f} versus about {normal_bench.excess_kurtosis:.1f} for a simulated normal series with the same mean and spread. "
             f"The worst day was {pct(dist.worst, 1)} on {dist.worst_date:%d %b %Y} and the best was {pct(dist.best, 1)} on {dist.best_date:%d %b %Y}. "
             "Points that leave the line at both ends of the quantile plot are the fat tails: models that assume normality understate them.")

with tab_clu:
    k1, k2 = st.columns(2)
    k1.metric("ARCH-LM p-value (10 lags)", pvalue(lm_p), help="Tests whether volatility clusters. Below 0.05 means it does.")
    k2.metric("Ljung-Box p-value on squared returns", pvalue(lb_p), help="Tests whether squared returns are autocorrelated.")
    c1, c2 = st.columns(2)
    with c1:
        ui.plot(charts.acf_chart(returns**2, 30), "ana_acf")
    with c2:
        ui.plot(charts.vol_chart(ins.rolling_vol), "ana_vol")
    verdict = "Volatility clusters: turbulent days tend to follow turbulent days, which is why a GARCH-type model is used for the simulations." if lm_p < 0.05 else "No strong evidence of volatility clustering in this window."
    st.write(verdict + " Bars outside the dotted lines in the left chart are statistically significant autocorrelations.")

with tab_out:
    k1, k2, k3 = st.columns(3)
    k1.metric("Flagged outlier days", f"{outl.flagged} of {outl.total}", pct(outl.flagged / outl.total, 1), delta_color="off", help="Days further than 3 robust standard deviations from the rolling 20-day median. About 0.3% would be flagged if returns were normal.")
    k2.metric("Std. deviation (all days)", pct(outl.std_all, 2))
    k3.metric("Std. deviation (outliers removed)", pct(outl.std_clean, 2), help="For illustration only. Outlier days are real crashes and rallies and belong in tail-risk measures.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Returns with outliers flagged**")
        ui.plot(charts.outlier_scatter(outl.frame), "ana_out_scatter")
    with c2:
        st.markdown("**Standard deviation vs robust (MAD) volatility**")
        ui.plot(charts.outlier_chart(outl.frame), "ana_out_vol")
    st.write("The robust measure reacts less to single extreme days than the standard deviation. Use it to describe typical volatility, and keep the extremes in your tail-risk numbers.")

with tab_stat:
    table = pd.DataFrame({
        "Series": ["Price level", "Daily returns"],
        "ADF p-value": [pvalue(st_price.adf_p), pvalue(st_ret.adf_p)],
        "KPSS p-value": [pvalue(st_price.kpss_p), pvalue(st_ret.kpss_p)],
        "Verdict": [st_price.verdict, st_ret.verdict],
    })
    st.dataframe(table, hide_index=True)
    if st_price.adf_p is None:
        st.info("Stationarity tests need the statsmodels package, which is not available in this environment.")
    st.write("ADF assumes the series wanders (a unit root) and looks for evidence against that. KPSS assumes it is stable and looks for evidence against that. "
             "Prices usually fail both, returns usually pass, which is why risk models work on returns rather than price levels. KPSS p-values are read from a table and are bounded between 0.01 and 0.10.")

with tab_tail:
    show = vt.copy()
    show["Confidence"] = show["Confidence"].map(lambda v: f"{v:.0%}")
    show["VaR"] = show["VaR"].map(lambda v: pct(v, 2))
    show["Expected shortfall"] = show["Expected shortfall"].map(lambda v: pct(v, 2))
    st.dataframe(show, hide_index=True)
    hv99 = float(vt[(vt.Method == "Historical") & (vt.Confidence == 0.99)]["VaR"].iloc[0])
    nv99 = float(vt[(vt.Method == "Normal") & (vt.Confidence == 0.99)]["VaR"].iloc[0])
    st.write(f"One-day loss estimates under three assumptions. At 99% confidence, the historical estimate is {pct(hv99, 2)} against {pct(nv99, 2)} if returns were normal. "
             "A big gap between the two is the cost of ignoring fat tails. Expected shortfall is always at least as large as VaR.")

with tab_use:
    u1, u2, u3 = st.columns(3)
    u1.markdown("<div class='vl-card'><h3>Companies</h3><p>Use tail scenarios for treasury stress tests, liquidity buffers and exposure limits. Check them against your own positions.</p></div>", unsafe_allow_html=True)
    u2.markdown("<div class='vl-card'><h3>Investors</h3><p>Compare scenario losses with your risk budget, and consider how crypto fits a diversified portfolio and your time horizon.</p></div>", unsafe_allow_html=True)
    u3.markdown("<div class='vl-card'><h3>Individuals</h3><p>Start with the downside: could you afford a large drawdown? Avoid leverage you do not understand and never rely on a single model.</p></div>", unsafe_allow_html=True)

st.caption(f"History: {hist.source} · {len(close):,} daily closes, {close.index[0].date()} to {close.index[-1].date()}. Latest price {usd(ins.price)}.")
ui.disclaimer()
ctx.facts = {
    "Skewness": f"{dist.skew:+.2f}", "Excess kurtosis": f"{dist.excess_kurtosis:.1f}", "Jarque-Bera p-value": pvalue(dist.jb_p),
    "ARCH-LM p-value": pvalue(lm_p), "Flagged outlier days": f"{outl.flagged} of {outl.total}",
    "Price stationarity": st_price.verdict, "Return stationarity": st_ret.verdict,
    "1-day 99% VaR (historical)": pct(hv99, 2), "1-day 99% VaR (normal)": pct(nv99, 2), "Annualised volatility": pct(ins.annual_vol),
}
ui.assistant_pane(assistant_slot, ctx)
