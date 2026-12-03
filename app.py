"""VolatilityLab entry point: page configuration, navigation and shared chrome.

Run with:  streamlit run app.py
"""
import streamlit as st
from PIL import Image

from volatilitylab.config import ASSETS_DIR
from volatilitylab.ui.theme import apply_theme, render_banner, render_sidebar_footer

st.set_page_config(
    page_title="VolatilityLab · Crypto risk analytics",
    page_icon=Image.open(ASSETS_DIR / "images" / "favicon.png"),
    layout="wide",
    initial_sidebar_state="expanded",
)
st.logo(str(ASSETS_DIR / "images" / "logo.svg"), size="large", icon_image=str(ASSETS_DIR / "images" / "favicon.png"))

PAGES = {
    "Analytics": [
        st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True),
        st.Page("views/simulations.py", title="Simulations", icon=":material/query_stats:", url_path="simulations"),
        st.Page("views/analysis.py", title="Analysis", icon=":material/insights:", url_path="analysis"),
    ],
    "Project": [
        st.Page("views/research.py", title="Research", icon=":material/science:", url_path="research"),
        st.Page("views/about.py", title="About", icon=":material/person:", url_path="about"),
    ],
}

apply_theme()
page = st.navigation(PAGES)
render_sidebar_footer()
render_banner()
page.run()
