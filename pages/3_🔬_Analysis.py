"""Explainable advanced risk analysis and audience-specific interpretation."""
from datetime import date,timedelta
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from analytics import load_close,get_insights,simulate
from ui import apply_theme,render_sidebar,page_header,set_context

st.set_page_config(page_title="Advanced analysis | VolatilityLab",page_icon="🔬",layout="wide")
apply_theme();render_sidebar("Advanced analysis")
page_header("03 / INTERPRETATION", "Advanced analysis", "Translate volatility and tail-risk statistics into transparent, audience-aware context—not a buy/sell signal.")
with st.sidebar:
    ticker=st.text_input("Ticker", "BTC-USD",key="analysis_ticker").strip().upper()
    years=st.select_slider("History",options=[1,2,3,5,8],value=3,key="analysis_years")
    horizon=st.slider("Scenario horizon",7,180,30,key="analysis_horizon")
try:
    today=date.today();close=load_close(ticker,today-timedelta(days=365*years),today)
    if len(close)<100:raise ValueError("At least 100 observations are needed.")
    info=get_insights(close);res=info["returns"];scenario=simulate(close,horizon,500)
    quantiles=scenario["quantiles"][:,-1];price=info["price"]
    z=(res-res.mean())/res.std() if res.std() else res*0
    skew=float(res.skew());excess_kurt=float(res.kurt());losses=-res.to_numpy()
    var95=float(np.quantile(losses,.95));var99=float(np.quantile(losses,.99));tail=losses[losses>=np.quantile(losses,.99)];es99=float(tail.mean()) if len(tail) else var99
    mad=float((res-res.median()).abs().median()*1.4826*np.sqrt(info["ann_factor"]))
    st.set_context if False else None
    set_context(f"Advanced analysis for {ticker}. Latest {price:.5f}, annualized volatility {info['annual_vol']:.2%}, trend {info['trend']}, regime {info['regime']}; return skewness {skew:.3f}; excess kurtosis {excess_kurt:.3f}; empirical VaR 95% {var95:.2%}; VaR 99% {var99:.2%}; expected shortfall 99% {es99:.2%}; robust annualized MAD volatility {mad:.2%}; scenario model {scenario['model']}, horizon {horizon} days, median end price {quantiles[2]:.5f}, 5th percentile {quantiles[0]:.5f}, 95th percentile {quantiles[4]:.5f}.")
    a,b,c,d=st.columns(4)
    a.metric("Annualized volatility",f"{info['annual_vol']:.1%}",info["regime"])
    b.metric("Historical 95% VaR · 1 day",f"{var95:.2%}")
    c.metric("Historical 99% VaR · 1 day",f"{var99:.2%}")
    d.metric("99% expected shortfall",f"{es99:.2%}")
    left,right=st.columns([1.2,1])
    with left:
        st.subheader("What do returns look like?")
        fig=go.Figure(go.Histogram(x=res,bins=55,marker_color="#70dba0",opacity=.8,name="Daily returns"))
        fig.add_vline(x=0,line_dash="dash",line_color="white")
        fig.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",height=330,xaxis_title="Daily simple return",yaxis_title="Observations",showlegend=False)
        st.plotly_chart(fig,use_container_width=True)
    with right:
        st.subheader("Tail and asymmetry checks")
        st.markdown(f"<div class='panel'><h3>Skewness · {skew:.2f}</h3><p>Negative values indicate a longer left tail in this sample. Skewness is sample-sensitive.</p><h3>Excess kurtosis · {excess_kurt:.2f}</h3><p>Normal returns have excess kurtosis 0. Positive values indicate more mass in the tails than a normal reference.</p><h3>Robust MAD volatility · {mad:.1%}</h3><p>Median absolute deviation is less sensitive to extreme observations than standard deviation.</p></div>",unsafe_allow_html=True)
    st.subheader(f"Scenario range · {horizon} days")
    st.write(f"Using **{scenario['model']}**, the illustrative terminal range is ${quantiles[0]:,.2f} (5th percentile) to ${quantiles[4]:,.2f} (95th percentile); median scenario ${quantiles[2]:,.2f}. This is a model range, not a price target.")
    st.markdown("### How to use this analysis")
    x,y,z=st.columns(3)
    x.markdown("<div class='panel'><div class='eyebrow'>FOR COMPANIES</div><h3>Plan for exposure</h3><p>Use tail scenarios for treasury stress testing, liquidity buffers and policy limits. Validate against your own cash flows and compliance needs.</p></div>",unsafe_allow_html=True)
    y.markdown("<div class='panel'><div class='eyebrow'>FOR INVESTORS</div><h3>Compare risk budgets</h3><p>Consider how scenario losses fit your diversified portfolio and investment horizon. A volatility estimate is not a forecast of return.</p></div>",unsafe_allow_html=True)
    z.markdown("<div class='panel'><div class='eyebrow'>FOR RETAIL USERS</div><h3>Start with downside</h3><p>Ask whether a large drawdown is affordable, avoid leverage you do not understand, and never risk essential funds.</p></div>",unsafe_allow_html=True)
    with st.expander("Method notes & limitations"):
        st.markdown("- Historical VaR is the empirical quantile of observed daily losses; expected shortfall averages losses in the corresponding tail.\n- Volatility annualization uses 365 for crypto-like continuous observations and 252 otherwise.\n- Returns can have fat tails, volatility clustering and changing regimes; past samples may not represent future conditions.\n- Parameter estimates and scenario paths are uncertain. This page does not determine suitability or provide personal financial advice.")
except Exception as exc:
    st.error(f"Analysis unavailable: {exc}")
