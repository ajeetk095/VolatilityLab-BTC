"""Global look and feel: stylesheet, sidebar brand and sidebar footer."""
from __future__ import annotations

import streamlit as st

from ..config import APP_NAME, ASSETS_DIR


@st.cache_resource(show_spinner=False)
def _stylesheet() -> str:
    return (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")


def apply_theme() -> None:
    st.markdown(f"<style>{_stylesheet()}</style>", unsafe_allow_html=True)


def render_sidebar_brand() -> None:
    """Brand block pinned to the top of the sidebar (call before st.navigation)."""
    with st.sidebar:
        st.markdown(
            "<div class='vl-side-brand'>"
            "<div class='vl-logo-mark'>VL</div>"
            "<div><p class='vl-brand'>Volatility<span>Lab</span></p>"
            "<p class='vl-tag'>Crypto risk &amp; scenario analytics</p></div>"
            "</div>",
            unsafe_allow_html=True,
        )


def render_sidebar_footer() -> None:
    with st.sidebar:
        st.markdown(
            "<div class='vl-side-foot'>"
            "<p class='vl-side-note'><b>Data sources</b><br>Yahoo Finance (history) · CoinGecko (live prices). "
            "Feeds can lag or be unavailable.</p>"
            "<p class='vl-side-note'><b>Disclaimer</b><br>Educational research tool, not investment advice.</p>"
            "</div>",
            unsafe_allow_html=True,
        )


__all__ = ["apply_theme", "render_sidebar_brand", "render_sidebar_footer"]
