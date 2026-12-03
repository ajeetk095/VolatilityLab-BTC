"""Global look and feel: stylesheet and sidebar footer."""
from __future__ import annotations

import streamlit as st

from ..config import ASSETS_DIR


@st.cache_resource(show_spinner=False)
def _stylesheet() -> str:
    return (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")


def apply_theme() -> None:
    st.markdown(f"<style>{_stylesheet()}</style>", unsafe_allow_html=True)


def render_sidebar_footer() -> None:
    with st.sidebar:
        st.markdown(
            "<p class='vl-side-note'>Prices: Yahoo Finance and CoinGecko, which can lag or be unavailable. "
            "Educational research tool, not investment advice.</p>",
            unsafe_allow_html=True,
        )
