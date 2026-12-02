"""Shared UI, theme, configuration and AI helper for VolatilityLab."""
import os
import requests
import streamlit as st

NAV = [
    ("Dashboard", "pages/1_📊_Dashboard.py"),
    ("Simulations", "pages/2_🧪_Simulations.py"),
    ("Advanced analysis", "pages/3_🔬_Analysis.py"),
    ("Research & methodology", "pages/4_📚_Research.py"),
    ("About the developer", "pages/5_👤_About.py"),
]


def apply_theme():
    st.markdown("""<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');
    :root{--ink:#eef3f1;--muted:#91a19c;--green:#a4f5c5;--bg:#08110f;--panel:#101d19;--line:#22332c}
    html,body,[class*="css"]{font-family:'DM Sans',sans-serif}.stApp{background:radial-gradient(ellipse at 75% 0%,#163026 0,transparent 35%),#08110f;color:var(--ink)}
    h1,h2,h3{font-family:'Space Grotesk',sans-serif!important;letter-spacing:-.04em;color:var(--ink)}h1{font-size:2.7rem!important}p,li{color:#c3d0ca;line-height:1.7}
    [data-testid="stSidebar"]{background:#0b1512;border-right:1px solid var(--line)}[data-testid="stSidebar"] *{color:var(--ink)}
    [data-testid="stSidebarNav"]{display:none!important}
    .eyebrow{font-family:'DM Mono',monospace;font-size:.72rem;letter-spacing:.13em;color:var(--green);margin:1rem 0}
    .hero-card,.panel,.metric-card{background:linear-gradient(140deg,#14251e,#0d1814);border:1px solid var(--line);border-radius:20px;padding:1.5rem;margin:.5rem 0 1rem}
    .hero-card{padding:2.2rem;min-height:290px}.hero-card h2{font-size:2.6rem;line-height:1.1}.hero-card p{max-width:560px}.panel h3{margin-top:0}
    .stButton>button,.stDownloadButton>button{border-radius:10px;border:1px solid #41634f;background:#153124;color:#dfffea;font-weight:600}
    [data-testid="stMetric"]{background:#101d19;padding:1rem;border:1px solid var(--line);border-radius:14px}[data-testid="stMetricValue"]{font-family:'Space Grotesk',sans-serif;color:var(--green)}
    .stAlert{border-radius:12px}.small-note{font-size:.82rem;color:var(--muted)}a{color:var(--green)!important}
    .lab-assistant-wrap{max-width:760px;margin:0 auto;padding:1rem 0 2.5rem}
    .lab-assistant-wrap [data-testid="stChatInput"]{position:relative!important;bottom:auto!important;left:auto!important;width:100%!important}
    [data-testid="stChatFloatingInputContainer"]{position:relative!important;bottom:auto!important;left:auto!important;width:100%!important;padding:0!important}
    </style>""", unsafe_allow_html=True)


def render_sidebar(active=""):
    """Navigation only; page controls and AI stay with page content."""
    with st.sidebar:
        st.markdown("# ◈ VolatilityLab")
        st.caption("CRYPTO RISK INTELLIGENCE")
        for title, path in NAV:
            st.page_link(path, label=("●  " if title == active else "   ") + title, use_container_width=True)
        st.divider()
        st.caption("Research project · MScFE 610 · Group 8665")
        st.caption("Market feed: Yahoo Finance · may be delayed")


def _get_secret(key, default=""):
    try:
        return st.secrets.get(key, default) or os.getenv(key, default)
    except Exception:
        return os.getenv(key, default)


def _chat_completion(messages):
    providers = [
        ("OpenRouter", _get_secret("OPENROUTER_API_KEY"), _get_secret("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"), "https://openrouter.ai/api/v1/chat/completions"),
        ("NVIDIA NIM", _get_secret("NVIDIA_API_KEY"), _get_secret("NVIDIA_MODEL", "meta/llama-3.3-70b-instruct"), "https://integrate.api.nvidia.com/v1/chat/completions"),
    ]
    errors = []
    for name, key, model, endpoint in providers:
        if not key:
            continue
        try:
            response = requests.post(endpoint, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, json={"model": model, "messages": messages, "temperature": 0.3, "max_tokens": 500}, timeout=30)
            if response.ok:
                return response.json()["choices"][0]["message"]["content"], name
            errors.append(f"{name} returned HTTP {response.status_code}")
        except requests.RequestException:
            errors.append(f"{name} is unavailable")
        except (ValueError, KeyError, IndexError):
            errors.append(f"{name} returned an unreadable response")
    if not any(provider[1] for provider in providers):
        return None, "Add OPENROUTER_API_KEY and/or NVIDIA_API_KEY to environment variables or Streamlit secrets to enable the assistant."
    return None, "No configured assistant provider responded. " + "; ".join(errors)


def render_chatbot():
    """Render a narrow, in-flow assistant at the end of the page."""
    st.markdown("<div class='lab-assistant-wrap'>", unsafe_allow_html=True)
    st.divider()
    st.markdown("## ✦ Lab assistant")
    st.caption("Ask about the information, charts, and metrics on this page.")
    if "lab_chat" not in st.session_state:
        st.session_state.lab_chat = []
    context = st.session_state.get("assistant_context", "No page context supplied yet.")
    for message in st.session_state.lab_chat[-6:]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    prompt = st.chat_input("Ask about this page…")
    if prompt:
        st.session_state.lab_chat.append({"role": "user", "content": prompt.strip()})
        messages = [
            {"role": "system", "content": "You are VolatilityLab's concise research explainer. Explain the supplied page context in plain language. Do not present outputs as certain forecasts or investment advice."},
            {"role": "system", "content": f"PAGE CONTEXT: {context}"},
        ] + st.session_state.lab_chat[-8:]
        with st.spinner("Checking available AI providers…"):
            answer, status = _chat_completion(messages)
        if answer:
            st.session_state.lab_chat.append({"role": "assistant", "content": answer})
            st.caption(f"Answered by {status}")
        else:
            st.warning(status)
        st.rerun()
    if st.session_state.lab_chat and st.button("Clear chat", key="clear_lab_chat"):
        st.session_state.lab_chat = []
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


def set_context(text):
    st.session_state["assistant_context"] = str(text)[:10000]


def page_header(kicker, title, description):
    st.markdown(f'<div class="eyebrow">{kicker}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(description)
