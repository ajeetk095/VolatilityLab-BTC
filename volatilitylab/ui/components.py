"""Reusable UI pieces shared by every page."""
from __future__ import annotations

from datetime import datetime, timezone

import streamlit as st

from .. import config
from ..assistant import PageContext, configured_providers, stream_answer
from ..formatting import usd
from ..security import RateLimiter, escape
from ..universe import Asset
from .charts import PLOT_CONFIG


def page_header(title: str, subtitle: str) -> None:
    st.markdown(f"<div class='vl-head'><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>", unsafe_allow_html=True)


def plot(fig, key: str) -> None:
    st.plotly_chart(fig, config=PLOT_CONFIG, key=key, use_container_width=True)



def asset_picker(universe: list[Asset], key: str, label: str = "Crypto asset") -> Asset:
    """Searchable dropdown over the top-100 universe. The choice is shared across pages (default Bitcoin)."""
    by_symbol = {a.symbol: a for a in universe}
    symbols = list(by_symbol)
    current = st.session_state.get("asset_symbol", config.DEFAULT_SYMBOL)
    if current not in by_symbol:
        current = symbols[0]

    chosen = st.selectbox(
        label, symbols, index=symbols.index(current), key=key,
        format_func=lambda s: f"{by_symbol[s].rank}. {by_symbol[s].name} ({s})",
        help="Type to search the 100 largest crypto assets by market cap.",
    )
    # Persist after rendering instead of using on_change: Streamlit disallows callbacks
    # on widgets inside forms (the simulation page uses this picker in a form).
    st.session_state["asset_symbol"] = chosen
    return by_symbol[chosen]


def disclaimer() -> None:
    st.markdown(
        "<p class='vl-note'>Educational research tool, not investment advice. Scenario ranges are model outputs, not forecasts or "
        "price targets. Crypto assets are highly volatile and you can lose your entire investment.</p>",
        unsafe_allow_html=True,
    )


def data_error(message: str, retry_key: str) -> None:
    st.error(message)
    if st.button("Retry", key=retry_key):
        from ..services import clear_market_caches

        clear_market_caches()
        st.rerun()


# ----------------------------------------------------------------------------------------------
# Live price card (refreshes itself every 30 s without re-running the page)
# ----------------------------------------------------------------------------------------------
@st.fragment(run_every="30s")
def live_price_card(asset: Asset, fallback_price: float | None, fallback_change: float | None) -> None:
    from ..services import quote

    q = quote(asset)
    if q:
        price, change = q.price, q.change_24h
        stamp = (q.updated_at or datetime.now(timezone.utc)).strftime("%H:%M:%S UTC")
        meta = f'<span class="vl-dot"></span>Live · updated {escape(stamp)} · {escape(q.source)}'
    elif fallback_price is not None:
        price, change = fallback_price, fallback_change
        meta = "Live quote unavailable · showing latest daily close"
    else:
        st.info("Live price is unavailable right now.")
        return
    cls = "" if change is None else ("up" if change >= 0 else "down")
    chg = "" if change is None else f'<span class="chg {cls}">{change:+.2%} <span style="font-weight:400;color:#5b6678">24h</span></span>'
    st.markdown(
        f'<div class="vl-live"><span class="name">{escape(asset.label)}</span><span class="price">{escape(usd(price))}</span>{chg}<span class="meta">{meta}</span></div>',
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------------------------------
# AI assistant: in-flow (never pinned), runs as a fragment so it never re-runs or blocks the page
# ----------------------------------------------------------------------------------------------
@st.fragment
def _assistant_body(ctx: PageContext) -> None:
    history: list[dict] = st.session_state.setdefault("vl_chat", [])
    limiter: RateLimiter = st.session_state.setdefault("vl_rate", RateLimiter(*config.ASSISTANT_RATE_LIMIT))
    box = st.container(height=320, border=True)

    clicked = None
    if ctx.suggestions:
        cols = st.columns(len(ctx.suggestions))
        for i, (col, text) in enumerate(zip(cols, ctx.suggestions)):
            if col.button(text, key=f"vl_chip_{ctx.page}_{i}"):
                clicked = text
    with st.form("vl_assistant_form", clear_on_submit=True):
        typed = st.text_input("Your question", max_chars=config.ASSISTANT_MAX_INPUT_CHARS, placeholder="Ask about this page, a metric or a term…", label_visibility="collapsed")
        sent = st.form_submit_button("Send")
    prompt = clicked or (typed.strip() if sent and typed and typed.strip() else None)

    with box:
        if not history and not prompt:
            st.caption("Ask what a chart or number means. Answers use the figures currently on this page.")
        for m in history:
            with st.chat_message(m["role"]):
                st.markdown(m["content"])
        if prompt:
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                if limiter.allow():
                    answer = st.write_stream(stream_answer(prompt, history, ctx)) or ""
                else:
                    answer = "You are sending messages quickly. Please wait a moment and try again."
                    st.markdown(answer)
            history.append({"role": "user", "content": prompt})
            history.append({"role": "assistant", "content": answer if isinstance(answer, str) else str(answer)})
            del history[:-40]  # bound memory

    foot = st.columns([3, 1])
    foot[0].caption("AI answers can be wrong. Not investment advice." if configured_providers() else "Built-in explainer mode: answers come from the page's own figures. Not investment advice.")
    if history and foot[1].button("Clear", key="vl_chat_clear"):
        history.clear()
        st.rerun(scope="fragment")


def assistant_pane(slot, ctx: PageContext) -> None:
    """Render the assistant into `slot` (a container created near the top of the page)."""
    with slot:
        with st.expander("Ask the assistant about this page"):
            _assistant_body(ctx)
