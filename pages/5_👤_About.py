"""Developer bio and optional Gmail SMTP contact form."""
import os
import ssl
import smtplib
from email.message import EmailMessage
import streamlit as st
from ui import apply_theme, render_sidebar, page_header, set_context, render_chatbot

st.set_page_config(page_title="About | VolatilityLab", page_icon="👤", layout="wide")
apply_theme()
render_sidebar("About the developer")
page_header("05 / THE PERSON BEHIND THE PROJECT", "About the developer", "A research project built to make financial econometrics more approachable and transparent.")
set_context("About the developer page for VolatilityLab-BTC, an MScFE 610 Financial Econometrics Group Work Project 1 by Group 8665.")
st.markdown("<div class='panel'><h3>A little about the project</h3><p>VolatilityLab-BTC explores how market data, statistical tests and volatility models can help explain risk. The interface is designed to keep model assumptions visible and make quantitative ideas more approachable.</p><p><b>Project</b> · MScFE 610 Financial Econometrics · Group Work Project 1 · Group 8665</p><p><b>Focus</b> · Crypto volatility · Risk diagnostics · Econometric research</p></div>", unsafe_allow_html=True)
st.divider()
st.subheader("Get in touch")
st.write("Gmail delivery requires server-side configuration; credentials are never displayed in the app.")

def secret(key, default=""):
    try:
        return st.secrets.get(key, default) or os.getenv(key, default)
    except Exception:
        return os.getenv(key, default)

if "contact_generation" not in st.session_state:
    st.session_state.contact_generation = 0
with st.form(f"contact_form_{st.session_state.contact_generation}", clear_on_submit=True):
    name = st.text_input("Name", max_chars=120)
    email = st.text_input("Email", max_chars=254)
    subject = st.text_input("Subject", max_chars=180)
    message = st.text_area("Message", height=160, max_chars=5000)
    send = st.form_submit_button("Send message", use_container_width=True)
if send:
    if not all([name.strip(), email.strip(), subject.strip(), message.strip()]):
        st.error("Please complete all fields before sending.")
    elif "@" not in email or "\n" in email:
        st.error("Please enter a valid email address.")
    else:
        sender = secret("GMAIL_ADDRESS")
        password = secret("GMAIL_APP_PASSWORD")
        recipient = secret("CONTACT_TO_EMAIL", sender)
        if not sender or not password or not recipient:
            st.error("Email delivery is not configured. Set GMAIL_ADDRESS, GMAIL_APP_PASSWORD, and CONTACT_TO_EMAIL in environment variables or Streamlit secrets.")
        else:
            mail = EmailMessage()
            mail["Subject"] = f"VolatilityLab contact: {subject.strip()}"
            mail["From"] = sender
            mail["To"] = recipient
            mail["Reply-To"] = email.strip()
            mail.set_content(f"Name: {name.strip()}\nEmail: {email.strip()}\nSubject: {subject.strip()}\n\n{message.strip()}")
            try:
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=20) as server:
                    server.login(sender, password)
                    server.send_message(mail)
                st.session_state.contact_generation += 1
                st.success("Message sent successfully.")
                st.rerun()
            except (OSError, smtplib.SMTPException) as exc:
                st.error(f"Could not deliver the message. Check Gmail app-password and SMTP configuration. Details: {exc}")
st.caption("Do not include passwords, API keys, or sensitive financial information.")
render_chatbot()
