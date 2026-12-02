"""Interactive market and tested-data scenario simulator."""
from datetime import date, timedelta
import plotly.graph_objects as go
import streamlit as st
from analytics import load_close, uploaded_close, simulate, get_insights
from ui import apply_theme, render_sidebar, page_header, set_context

st.set_page_config(page_title="Simulations | VolatilityLab", page_icon="🧪", layout="wide")
apply_theme(); render_sidebar("Simulations")
page_header("02 / SCENARIO STUDIO", "Simulations", "Choose an asset, market context, sample, and horizon. Every control updates the scenario analysis.")
with st.sidebar:
    st.markdown("### Simulation controls")
    ticker=st.text_input("Yahoo Finance ticker", "BTC-USD", key="sim_ticker").strip().upper()
    asset=st.selectbox("Asset type",["Cryptocurrency","Other digital asset / token"])
    country=st.selectbox("Country / regulatory context",["Global / decentralized","United States","United Kingdom","European Union","India","Other"])
    market=st.selectbox("Market context",["Spot","Exchange-traded product","Custom / research"])
    source=st.radio("Input data",["Live market data","Upload tested CSV"])
    years=st.select_slider("Data lookback",options=[1,2,3,5,8],value=2)
    horizon=st.slider("Scenario horizon (days)",7,180,30)
    npaths=st.select_slider("Number of paths",options=[250,500,1000,2000],value=1000)
    upload=st.file_uploader("Upload CSV: date + Close",type=["csv"]) if source=="Upload tested CSV" else None

try:
    if source=="Upload tested CSV":
        if upload is None:
            st.info("Upload a tested CSV to continue. Required: a date/time column and Close, Adj Close, or Price column.")
            st.stop()
        close=uploaded_close(upload)
        label=f"Uploaded tested data · {upload.name}"
    else:
        today=date.today(); close=load_close(ticker,today-timedelta(days=365*years),today)
        label=f"Yahoo Finance · {ticker}"
    if len(close)<100: raise ValueError(f"Only {len(close)} valid observations found; at least 100 are needed.")
    insights=get_insights(close)
    st.caption(f"{label} · context: {asset} / {country} / {market} · {close.index[0].date()}—{close.index[-1].date()} · {len(close):,} observations")
    result=simulate(close,horizon,npaths)
    set_context(f"Simulation page. Ticker {ticker}; source {label}; country/context {country}; market {market}; asset {asset}; period {close.index[0].date()} to {close.index[-1].date()}; latest price {insights['price']:.5f}; annual volatility {insights['annual_vol']:.2%}; method {result['model']}; horizon {horizon} days; paths {npaths}; 95% historical one-day VaR {result['var95']:.2%}; 99% VaR {result['var99']:.2%}; 99% expected shortfall {result['es99']:.2%}; probability of scenario ending below current price {result['prob_below']:.1%}.")
    x,y,z=st.columns(3)
    x.metric("Latest observed close",f"${insights['price']:,.2f}")
    y.metric("Annualized realized volatility",f"{insights['annual_vol']:.1%}",insights['regime'])
    z.metric("Simulation method",result["model"])
    q=result["quantiles"]
    fig=go.Figure()
    steps=list(range(1,horizon+1))
    fig.add_trace(go.Scatter(x=steps,y=q[4],line=dict(width=0),showlegend=False,hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=steps,y=q[0],fill="tonexty",fillcolor="rgba(104,177,255,.13)",line=dict(width=0),name="5th–95th percentile band"))
    fig.add_trace(go.Scatter(x=steps,y=q[3],line=dict(width=0),showlegend=False,hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=steps,y=q[1],fill="tonexty",fillcolor="rgba(164,245,197,.18)",line=dict(width=0),name="25th–75th percentile band"))
    fig.add_trace(go.Scatter(x=steps,y=q[2],name="Median scenario",line=dict(color="#a4f5c5",width=2.5)))
    fig.add_hline(y=insights["price"],line_dash="dash",line_color="#94a39e",annotation_text="Latest close")
    fig.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",height=430,margin=dict(l=10,r=10,t=24,b=10),xaxis_title="Days ahead",yaxis_title="Scenario price",legend=dict(orientation="h",y=1.12))
    st.plotly_chart(fig,use_container_width=True)
    names=["Stress · 5th percentile","Lower · 25th percentile","Median scenario","Upper · 75th percentile","Upside · 95th percentile"]
    end_prices=q[:,-1]
    st.dataframe({"Scenario":names,"End price":end_prices.round(2),"Change from current":(end_prices/insights["price"]-1).round(3),"Illustrative $10,000 value":(10000*end_prices/insights["price"]).round(0)},hide_index=True,use_container_width=True)
    c1,c2=st.columns(2)
    c1.metric("One-day historical VaR · 95%",f"{result['var95']:.2%}")
    c2.metric("One-day historical expected shortfall · 99%",f"{result['es99']:.2%}")
    st.info(f"In these simulated paths, {result['prob_below']:.0%} end below the starting price. This is a property of the chosen model/sample, not a real-world probability. Scenario paths assume past behavior offers a useful reference and cannot anticipate news, liquidity shocks, or regime changes.")
    st.caption("VaR/expected-shortfall figures use empirical daily returns; simulation model attempts GJR-GARCH with Student-t errors and falls back to a historical bootstrap if fitting fails. Country and market selectors are metadata only; they do not modify the data feed.")
except Exception as exc:
    st.error(f"Simulation could not be completed: {exc}")
