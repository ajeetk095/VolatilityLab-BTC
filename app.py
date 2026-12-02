"""VolatilityLab multipage Streamlit entry point."""
import streamlit as st
from ui import apply_theme, render_sidebar, page_header, set_context, render_chatbot

st.set_page_config(page_title="VolatilityLab | Crypto risk intelligence", page_icon="◈", layout="wide", initial_sidebar_state="expanded")
apply_theme()
render_sidebar("Dashboard")
page_header("DIGITAL ASSET RISK INTELLIGENCE · MSCFE 610", "See the risk. Understand the range.", "VolatilityLab turns Bitcoin market data into transparent, scenario-based risk insights.")
set_context("VolatilityLab home page. Users can inspect market context, configure scenario simulations, explore advanced analysis, browse research files, and ask the page assistant for explanations.")
left, right = st.columns([1.25, 1], gap="large")
with left:
    st.markdown("<div class='hero-card'><div class='eyebrow'>FROM MARKET SIGNALS TO RISK CONTEXT</div><h2>Make uncertainty<br>easier to see.</h2><p>Explore volatility, stress scenarios, and the methods behind the numbers.</p></div>", unsafe_allow_html=True)
    st.page_link("pages/1_📊_Dashboard.py", label="Explore the dashboard →", use_container_width=True)
with right:
    st.markdown("<div class='panel'><h3>Inside the lab</h3><p><b>01 · Dashboard</b><br>Market snapshot and key risk signals.</p><p><b>02 · Simulations</b><br>Run configurable scenarios against selected historical data.</p><p><b>03 · Advanced analysis</b><br>Interpret return distributions and tail risks.</p><p><b>04 · Research</b><br>Read methodology and inspect project artifacts in the app.</p></div>", unsafe_allow_html=True)
st.info("**Important:** Scenario ranges are not price targets. Crypto assets are highly volatile and you can lose your entire investment. This educational research tool is not investment advice.")
render_chatbot()
