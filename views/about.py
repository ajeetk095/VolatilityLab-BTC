"""About the developer, with a Gmail-backed contact form."""
from __future__ import annotations

import time

import streamlit as st

from volatilitylab import config, contact
from volatilitylab.assistant import PageContext
from volatilitylab.security import RateLimiter
from volatilitylab.ui import components as ui

PHOTO = config.ASSETS_DIR / "images" / "ajeet-kumar.jpg"

ui.page_header("About the developer", "The person behind VolatilityLab.")
assistant_slot = st.container()


@st.cache_resource(show_spinner=False)
def _daily_limiter() -> RateLimiter:
    return RateLimiter(config.CONTACT_DAILY_CAP, 86400)


photo_col, text_col = st.columns([1, 2.6], gap="large")
with photo_col:
    if PHOTO.is_file():
        st.image(str(PHOTO), width=250)
with text_col:
    st.markdown(
        """
<div class="vl-about">
  <div class="vl-status"><span class="vl-dot"></span>Open to work · Fresher · Available to join immediately</div>
  <h1 style="margin-top:.8rem">Ajeet Kumar</h1>
  <div class="role">Aspiring quantitative researcher and financial engineer · Bangalore, India</div>
  <p class="bio">I turn market data into decisions. I hold an M.Sc. in Financial Engineering from WorldQuant University (88%)
  and an M.Tech in Computer Science from NSUT, Delhi. I build in Python, C++ and SQL, from Black-Litterman portfolios and
  Monte Carlo engines to computer-vision systems, and I won 1st place at the Algo8 ML Hackathon at IIT Kanpur.
  I am looking for a quant research or financial engineering team with a hard problem.</p>
  <div>
    <span class="vl-chip">Python</span><span class="vl-chip">C++</span><span class="vl-chip">SQL</span>
    <span class="vl-chip">Markowitz MVO</span><span class="vl-chip">Black-Litterman</span><span class="vl-chip">Monte Carlo</span>
    <span class="vl-chip">Fama-French</span><span class="vl-chip">GARCH</span><span class="vl-chip">Random Forest</span><span class="vl-chip">Deep learning</span>
  </div>
</div>""",
        unsafe_allow_html=True,
    )
    links = [(label, url) for label, url in (("LinkedIn", config.get_secret("LINKEDIN_URL")), ("GitHub", config.get_secret("GITHUB_URL"))) if url.startswith("https://")]
    if links:
        for col, (label, url) in zip(st.columns(len(links) + 2)[: len(links)], links):
            col.link_button(label, url)

c1, c2, c3 = st.columns(3)
c1.markdown(
    "<div class='vl-card'><h3>Education</h3><ul>"
    "<li>M.Sc. Financial Engineering, WorldQuant University (88%)</li>"
    "<li>M.Tech Computer Science and Engineering, Netaji Subhas University of Technology, New Delhi (CGPA 7.92)</li>"
    "<li>B.Tech Information Technology, Dr. A.P.J. Abdul Kalam Technical University</li></ul></div>",
    unsafe_allow_html=True,
)
c2.markdown(
    "<div class='vl-card'><h3>Experience</h3><ul>"
    "<li>Amul GCMMF: AI-driven defect detection with computer vision</li>"
    "<li>Algo8.ai: AI-driven defect detection with computer vision</li>"
    "<li>Projects: portfolio optimisation, Fama-French factor analysis, covariance denoising</li></ul></div>",
    unsafe_allow_html=True,
)
c3.markdown(
    "<div class='vl-card'><h3>Recognition</h3><ul>"
    "<li>1st place, Algo8 ML Hackathon, IIT Kanpur</li>"
    "<li>Felicitated by the President of India for academic excellence</li></ul></div>",
    unsafe_allow_html=True,
)

st.markdown("### Get in touch")
st.write("Hiring for quantitative research or financial engineering? Send a message and I will reply by email.")

if not contact.is_configured():
    st.info("The contact form is not available right now. Please check back soon.")
else:
    with st.form("contact_form", clear_on_submit=True):
        a, b = st.columns(2)
        name = a.text_input("Your name", max_chars=120)
        email = b.text_input("Your email", max_chars=254)
        subject = st.text_input("Subject", max_chars=160)
        message = st.text_area("Message", height=150, max_chars=5000)
        send = st.form_submit_button("Send message", type="primary")
    if send:
        now = time.monotonic()
        last = st.session_state.get("contact_last_sent", -1e9)
        error = contact.validate(name, email, subject, message)
        if error:
            st.error(error)
        elif now - last < config.CONTACT_COOLDOWN_SECONDS:
            st.warning(f"Please wait {int(config.CONTACT_COOLDOWN_SECONDS - (now - last))} seconds before sending another message.")
        elif not _daily_limiter().allow():
            st.error("The contact form has reached its daily limit. Please try again tomorrow.")
        else:
            with st.spinner("Sending…"):
                result = contact.send(name, email, subject, message)
            if result.ok:
                st.session_state["contact_last_sent"] = now
                st.success(result.message)
            else:
                st.error(result.message)
    st.caption("Please do not include passwords or sensitive financial information.")

ctx = PageContext(
    "About the developer", "",
    facts={"Developer": "Ajeet Kumar, Bangalore, India", "Status": "Fresher, available to join immediately", "Target roles": "Quantitative research, financial engineering",
           "Education": "M.Sc. Financial Engineering (WorldQuant University, 88%); M.Tech CSE (NSUT); B.Tech IT (AKTU)"},
    notes="The page shows the developer's profile and a contact form. Do not invent contact details.",
    suggestions=["What is the developer looking for?", "What skills does Ajeet have?"],
)
ui.disclaimer()
ui.assistant_pane(assistant_slot, ctx)
