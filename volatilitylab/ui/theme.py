"""Global look and feel: stylesheet, recruiter notification, sidebar footer."""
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


@st.cache_resource(show_spinner=False)
def _stylesheet() -> str:
    return (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")


def apply_theme() -> None:
    st.markdown(f"<style>{_stylesheet()}</style>", unsafe_allow_html=True)


def render_banner() -> None:
    """Render a static, responsive notice so every message remains visible (no clipped marquee)."""
    items = "".join(
        '<span style="display:inline-block;max-width:100%;margin:0 1.25rem 0.4rem 0;white-space:normal;overflow-wrap:anywhere;">'
        f"{item}</span>"
        for item in _BANNER_ITEMS
    )
    banner = (
        '<section role="status" aria-label="Developer availability" '
        'style="box-sizing:border-box;width:100%;margin:0 0 1rem;padding:0.85rem 1rem;'
        'border:1px solid #cbd5e1;border-left:5px solid #0b8f5a;border-radius:10px;'
        'background:#f8fafc;color:#0f172a;overflow:visible;">'
        '<div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.35rem 0.65rem;margin-bottom:0.55rem;">'
        '<span aria-hidden="true" style="display:inline-block;width:0.55rem;height:0.55rem;'
        'flex:none;border-radius:50%;background:#0b8f5a;"></span>'
        '<strong style="font-size:0.95rem;">Open to work</strong>'
        '</div>'
        '<div style="display:flex;flex-wrap:wrap;align-items:flex-start;line-height:1.55;font-size:0.86rem;">'
        f"{items}</div></section>"
    )
    st.markdown(banner, unsafe_allow_html=True)


def render_sidebar_footer() -> None:
    with st.sidebar:
        st.markdown(
            "<p class='vl-side-note'>Prices: Yahoo Finance and CoinGecko, which can lag or be unavailable. "
            "Educational research tool, not investment advice.</p>",
            unsafe_allow_html=True,
        )
