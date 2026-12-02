"""VolatilityLab dashboard: current market context and risk signals."""
from datetime import date, timedelta
import plotly.graph_objects as go
import streamlit as st
from analytics import load_close, get_insights
from ui import apply_theme, render_sidebar, page_header, set_context, render_chatbot

st.set_page_config(page_title="Dashboard | VolatilityLab", page_icon="📊", layout="wide")
apply_theme()
render_sidebar("Dashboard")
page_header("01 / MARKET PULSE", "Dashboard", "A clear, at-a-glance view of crypto price context, volatility and model caveats.")

st.markdown("### Market controls")
control1, control2 = st.columns([2, 1])
with control1:
    ticker = st.text_input("Dashboard ticker", "BTC-USD", key="dash_ticker").strip().upper()
with control2:
    years = st.select_slider("History window", options=[1, 2, 3, 5, 8], value=2, key="dash_years")

try:
    end = date.today()
    start = end - timedelta(days=365 * years)
    close = load_close(ticker, start, end)
    if len(close) < 30:
        raise ValueError("Not enough valid observations. Try another ticker or range.")
    insight = get_insights(close)
    set_context(f"Dashboard for {ticker}. Current close {insight['price']:.4f}; recent change {insight['change']:.2%}; annualized realized volatility {insight['annual_vol']:.2%}; regime {insight['regime']}; trend {insight['trend']}.")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(f"{ticker} · latest close", f"${insight['price']:,.2f}", f"{insight['change']:+.2%}")
    m2.metric("30-day realized vol · annualized", f"{insight['annual_vol']:.1%}")
    m3.metric("Volatility regime", insight["regime"], f"{insight['vol_rank']:.0%} historical percentile")
    m4.metric("Price trend context", insight["trend"])
    chart = go.Figure()
    chart.add_trace(go.Scatter(x=close.index, y=close.values, name="Close", line=dict(color="#a4f5c5", width=2), fill="tozeroy", fillcolor="rgba(164,245,197,.06)"))
    chart.add_trace(go.Scatter(x=close.index, y=close.rolling(30).mean(), name="30-day average", line=dict(color="#77a7ff", width=1.5)))
    chart.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=390, margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.1), yaxis_title="Adjusted close", xaxis_title="Date")
    st.plotly_chart(chart, use_container_width=True)
    a, b = st.columns(2)
    a.markdown(f"<div class='panel'><div class='eyebrow'>WHAT THE SIGNALS SAY</div><h3>{insight['regime']} volatility · {insight['trend'].lower()}</h3><p>30-day realized volatility is at the {insight['vol_rank']:.0%} historical percentile. This is context, not a price forecast.</p></div>", unsafe_allow_html=True)
    b.markdown("<div class='panel'><div class='eyebrow'>HOW TO READ THIS PAGE</div><h3>Context, not a call to trade</h3><p>Trend uses price relative to 50- and 200-day averages. The volatility percentile compares recent realized volatility with the selected history.</p></div>", unsafe_allow_html=True)
    st.caption(f"Source: Yahoo Finance via yfinance · adjusted daily close · {close.index[0].date()}—{close.index[-1].date()}. Market data can be delayed or unavailable.")
except Exception as exc:
    st.error(f"Could not load dashboard data for {ticker}: {exc}")
    set_context(f"Dashboard data issue for {ticker}: {exc}")
render_chatbot()
