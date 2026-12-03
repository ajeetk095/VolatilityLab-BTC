"""VolatilityLab entry point: page configuration, navigation and shared chrome.

Run with:  streamlit run app.py
"""
import streamlit as st
from volatilitylab.config import ASSETS_DIR
from volatilitylab.ui.theme import apply_theme, render_sidebar_brand, render_sidebar_footer


def _favicon() -> "str | st._FaviconInput":
    """Return the favicon path, or a safe emoji fallback if the asset is missing."""
    path = ASSETS_DIR / "images" / "favicon.png"
    return str(path) if path.is_file() else "📊"


st.set_page_config(
    page_title="VolatilityLab · Crypto risk analytics",
    page_icon=_favicon(),
    layout="wide",
    initial_sidebar_state="expanded",
)

_logo = ASSETS_DIR / "images" / "logo.svg"
_icon = ASSETS_DIR / "images" / "favicon.png"
if _logo.is_file():
    try:
        st.logo(str(_logo), size="large", icon_image=str(_icon) if _icon.is_file() else None)
    except Exception:
        pass  # logo is decorative; never let it break startup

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
render_sidebar_brand()
# Set this explicitly so the page links are always rendered in the sidebar,
# independent of Streamlit's default navigation-position configuration.
page = st.navigation(PAGES, position="sidebar")
render_sidebar_footer()
page.run()
