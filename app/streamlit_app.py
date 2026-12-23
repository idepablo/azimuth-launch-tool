"""AZIMUTH: launch-market intelligence.

Entry point. Run locally from the repository root with:
    streamlit run app/streamlit_app.py
"""
import importlib
import os
import sys
import threading
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="AZIMUTH",
    page_icon=":material/explore:",
    layout="wide",
)


@st.cache_resource
def _reload_state():
    return {"lock": threading.Lock(), "loaded": {}}


def refresh_modules():
    """Reload shared modules whose file changed since they were loaded.

    After an update the server reads the pages fresh but can keep the old shared
    modules in memory, and a page then calls something they do not have yet.
    """
    state = _reload_state()
    with state["lock"]:
        changed = False
        for name in ("changelog", "data", "ui", "ask"):   # in import order
            modified = os.path.getmtime(Path(__file__).parent / f"{name}.py")
            changed = changed or state["loaded"].get(name) != modified
            if changed and name in sys.modules:
                importlib.reload(sys.modules[name])
            state["loaded"][name] = modified


refresh_modules()


def market_redirect():
    """The home page lives at /; old or typed links to /market still work."""
    st.switch_page("views/market.py", query_params=dict(st.query_params))


pages = [
    st.Page("views/market.py", title="Market Overview", url_path="home", default=True),
    st.Page("views/launch_map.py", title="Launch Map", url_path="map"),
    st.Page("views/year.py", title="Year in Review", url_path="year"),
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
