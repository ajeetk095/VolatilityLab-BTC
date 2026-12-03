"""Dashboard: live price and risk snapshot for any of the top-100 crypto assets (Bitcoin by default)."""
from __future__ import annotations

import streamlit as st

from volatilitylab import quant, services
from volatilitylab.assistant import PageContext
from volatilitylab.data import DataError
from volatilitylab.formatting import compact_usd, pct, usd
from volatilitylab.ui import charts, components as ui

WINDOWS = {"6M": 0.5, "1Y": 1, "2Y": 2, "3Y": 3, "5Y": 5}

ui.page_header("Dashboard", "Live price, volatility and risk for the 100 largest crypto assets. Bitcoin is shown by default.")
assistant_slot = st.container()

universe = services.universe()
left, right = st.columns([2, 1])
with left:
    asset = ui.asset_picker(universe, "dash_asset")
with right:
    window = st.radio("History", list(WINDOWS), index=2, horizontal=True, key="dash_window")
if asset.note:
    st.caption(asset.note)

ctx = PageContext("Dashboard", asset.label, notes="The user is viewing live price, volatility, drawdown and market overview.",
                  suggestions=["What does volatility regime mean?", "Explain 95% VaR", "How do I read drawdown?"])
try:
    hist = services.history(asset, WINDOWS[window])
    close = hist.close
    if len(close) < 60:
        raise DataError("Not enough price history in this window. Choose a longer window or another asset.")
    ins = quant.get_insights(close)
except DataError as exc:
    ui.data_error(str(exc), "dash_retry")
    ui.assistant_pane(assistant_slot, ctx)
    ui.disclaimer()
    st.stop()
except ValueError as exc:
    st.error(f"This asset cannot be analysed right now: {exc}")
    ui.assistant_pane(assistant_slot, ctx)
    ui.disclaimer()
    st.stop()

ui.live_price_card(asset, ins.price, ins.change_1d)

a, b, c = st.columns(3)
a.metric("30-day volatility (annualised)", pct(ins.annual_vol), help="How widely daily returns have swung over the last 30 days, scaled to a yearly figure.")
b.metric("Volatility regime", ins.regime, f"{ins.vol_rank:.0%} percentile", delta_color="off", help="Today's 30-day volatility compared with the same measure on every day in the selected history.")
c.metric("Price trend", ins.trend, help="Price versus its 50- and 200-day averages. Describes the past, not the future.")
d, e, f = st.columns(3)
d.metric("Worst fall from a peak", pct(ins.max_drawdown), help="Largest peak-to-trough decline in the selected window.")
e.metric("Below the recent peak by", pct(-ins.current_drawdown if ins.current_drawdown < 0 else 0.0), help="How far the latest price sits under its highest price in the window.")
f.metric("Typical worst day (95% VaR)", pct(ins.var95, 2), help="A daily loss this large or larger happened on about 1 in 20 days.")

tab_price, tab_vol, tab_risk, tab_market = st.tabs(["Price", "Volatility", "Risk", "Market overview"])
with tab_price:
    ui.plot(charts.price_chart(close), "dash_price")
with tab_vol:
    ui.plot(charts.vol_chart(ins.rolling_vol), "dash_vol")
    st.caption(f"The dotted line is the median reading. Volatility is currently {ins.regime.lower()} relative to this window.")
with tab_risk:
    r1, r2 = st.columns(2)
    with r1:
        st.markdown("**Drawdown from peak**")
        ui.plot(charts.drawdown_chart(quant.drawdown(close)), "dash_dd")
    with r2:
        st.markdown("**Distribution of daily returns**")
        ui.plot(charts.returns_hist(ins.returns, ins.var95), "dash_hist")
with tab_market:
    mk = services.markets_frame()
    if mk.empty:
        st.info("The market overview is temporarily unavailable. Price charts above are unaffected.")
    else:
        view = mk.head(25).copy()
        view["Price"] = view["Price"].map(usd)
        view["Market cap"] = view["Market cap"].map(compact_usd)
        view["24h volume"] = view["24h volume"].map(compact_usd)
        st.dataframe(
            view, hide_index=True,
            column_config={
                "24h %": st.column_config.NumberColumn("24h", format="%+.2f%%"),
                "7d %": st.column_config.NumberColumn("7d", format="%+.2f%%"),
            },
        )
        st.caption("Top 25 by market capitalisation. Source: CoinGecko, refreshed about every 5 minutes.")

note = f" {hist.note}" if hist.note else ""
st.caption(f"History: {hist.source} · {len(close):,} daily closes, {close.index[0].date()} to {close.index[-1].date()}.{note}")
ui.disclaimer()

ctx.facts = {
    "Latest price": usd(ins.price), "1-day change": pct(ins.change_1d, 2, True), "30-day annualised volatility": pct(ins.annual_vol),
    "Volatility regime": f"{ins.regime} ({ins.vol_rank:.0%} percentile)", "Trend": ins.trend,
    "Worst fall from a peak": pct(ins.max_drawdown), "1-day 95% VaR": pct(ins.var95, 2), "1-day 99% expected shortfall": pct(ins.es99, 2),
    "History window": f"{window} ({len(close):,} days)", "Data source": hist.source,
}
ui.assistant_pane(assistant_slot, ctx)
