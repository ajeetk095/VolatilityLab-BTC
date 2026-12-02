"""VolatilityLab — multipage Streamlit entry point."""
import streamlit as st
from ui import apply_theme, render_sidebar

st.set_page_config(page_title="VolatilityLab | Crypto risk intelligence", page_icon="◈", layout="wide", initial_sidebar_state="expanded")
apply_theme()
render_sidebar("Dashboard")

st.markdown('<div class="eyebrow">DIGITAL ASSET RISK INTELLIGENCE · MSCFE 610</div>', unsafe_allow_html=True)
st.title("See the risk. Understand the range.")
st.markdown("### VolatilityLab turns Bitcoin market data into transparent, scenario-based risk insights.")
st.write("Explore live market context, configure a simulation, and learn what volatility models can—and cannot—tell you. This research project is an educational decision-support tool, not investment advice.")

left, right = st.columns([1.25, 1], gap="large")
with left:
    st.markdown("<div class='hero-card'><div class='eyebrow'>FROM MARKET SIGNALS TO RISK CONTEXT</div><h2>Make uncertainty<br>easier to see.</h2><p>Explore volatility, stress scenarios, and the methods behind the numbers—with your own assets, dates, and assumptions.</p></div>", unsafe_allow_html=True)
    st.page_link("pages/1_📊_Dashboard.py", label="Explore the dashboard →", use_container_width=True)
with right:
    st.markdown("<div class='panel'><h3>Inside the lab</h3><p><b>01 · Dashboard</b><br>Market snapshot and key risk signals.</p><p><b>02 · Simulations</b><br>Customize an interactive scenario run.</p><p><b>03 · Analysis</b><br>Interpret risk metrics and model limits.</p><p><b>04 · Research</b><br>Methods, formulas, notebook, report and slides.</p><p><b>05 · About</b><br>Project author and contact form.</p></div>", unsafe_allow_html=True)

st.info("**Important:** Scenario ranges are not price targets. Crypto assets are highly volatile and you can lose your entire investment. Do your own research and consult a qualified professional.")
