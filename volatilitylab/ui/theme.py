"""Global look and feel: stylesheet, recruiter ticker, sidebar footer."""
from __future__ import annotations

import streamlit as st

from ..config import ASSETS_DIR

_BANNER_ITEMS = (
    "Fresher, available to join immediately",
    "Seeking quantitative research and financial engineering roles",
    "M.Sc. Financial Engineering, WorldQuant University",
    "Python · C++ · SQL",
    "Based in Bangalore, India",
    "Recruiters: open the About page to get in touch",
)


def _ticker_group(*, hidden: bool = False) -> str:
    """Build one ticker group; mark the visual duplicate as hidden from assistive technology."""
    aria_hidden = ' aria-hidden="true"' if hidden else ""
    items = "".join(f"<span>{item}</span>" for item in _BANNER_ITEMS)
    return f'<div class="vl-marquee-group"{aria_hidden}>{items}</div>'


_BANNER = (
    '<div class="vl-banner" role="status" aria-label="Developer availability">'
    '<div class="vl-pill"><span class="vl-dot"></span><span class="txt">Open to work</span></div>'
    '<div class="vl-track"><div class="vl-marquee">'
    f"{_ticker_group()}{_ticker_group(hidden=True)}"
    "</div></div></div>"
)


@st.cache_resource(show_spinner=False)
def _stylesheet() -> str:
    return (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")


def apply_theme() -> None:
    st.markdown(f"<style>{_stylesheet()}</style>", unsafe_allow_html=True)


def render_banner() -> None:
    st.markdown(_BANNER, unsafe_allow_html=True)


def render_sidebar_footer() -> None:
    with st.sidebar:
        st.markdown(
            "<p class='vl-side-note'>Prices: Yahoo Finance and CoinGecko, which can lag or be unavailable. "
            "Educational research tool, not investment advice.</p>",
            unsafe_allow_html=True,
        )
