"""AZIMUTH: launch-market intelligence.

Entry point. Run locally from the repository root with:
    streamlit run app/streamlit_app.py
"""
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="AZIMUTH",
    page_icon=":material/explore:",
    layout="wide",
)


def market_redirect():
    """The home page lives at /; old or typed links to /market still work."""
    st.switch_page("views/market.py", query_params=dict(st.query_params))


pages = [
    st.Page("views/market.py", title="Market Overview", url_path="home", default=True),
    st.Page("views/maturation.py", title="Maturation Race", url_path="maturation"),
    st.Page("views/vehicle.py", title="Vehicles", url_path="vehicle"),
    st.Page("views/simulator.py", title="Scenario Simulator", url_path="simulator"),
    st.Page("views/ask.py", title="Ask AZIMUTH", url_path="ask"),
    st.Page("views/methodology.py", title="Methodology", url_path="methodology"),
    st.Page(market_redirect, title="Market", url_path="market", visibility="hidden"),
]

st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")
nav = st.navigation(pages, position="top")
nav.run()
