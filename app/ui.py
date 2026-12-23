"""Shared look: colors, page header, chart styling, formatting."""
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

import changelog
import data

AMBER = "#F2A33A"   # the focus vehicle / highlight
BLUE = "#6CB6FF"    # the field
LIGHT = "#C9D1D9"
MUTED = "#9AA7B4"
GRID = "#263040"
PANEL = "#151B23"

# categorical series: distinct in lightness as well as hue
SERIES = [AMBER, BLUE, LIGHT, "#3FB68B", "#C38BFF", "#E46F6F", "#7D8B99", "#F7D774"]


def header(title, subtitle):
    st.title(title)
    st.caption(subtitle)


def start_with(key, value):
    """Set a control's starting value once, before it is drawn.

    A control whose value is passed in again on every run is rebuilt each time
    the link changes, and loses taps made meanwhile. With a key and a value set
    only once, it stays the same control.
    """
    if key not in st.session_state:
        st.session_state[key] = value


def data_as_of():
    m = data.manifest()
    as_of = datetime.strptime(m["data_as_of"], "%Y-%m-%d").strftime("%d %b %Y")
    return as_of


def footer():
    m = data.manifest()
    st.divider()
    st.caption(
        f"Data through {data_as_of()} · {m['tables']['fct_launches']:,} launches · "
        "Source: Launch Library 2 (The Space Devs) · Refreshed daily · "
        "[Methodology](/methodology) · "
        "[Code](https://github.com/idepablo/azimuth-launch-tool)"
    )
    exported = datetime.strptime(m["exported_at"][:10], "%Y-%m-%d").strftime("%d %b %Y")
    vehicles = data.table("dim_vehicle")
    pending = int((vehicles["vehicle_class"] == "unclassified").sum())
    status = f"Last refresh {exported}"
    if pending:
        status += (f" · {pending} new vehicle{'s' if pending != 1 else ''} awaiting "
                   "classification, not yet counted")
    st.caption(status)
    st.caption("© 2026 Ignacio de Pablo. All rights reserved. "
               "Launch data © The Space Devs, used with attribution.")
    whats_new("footer_whats_new")


@st.dialog("What's new in AZIMUTH", width="medium")
def _whats_new_dialog():
    for version, when, changes in changelog.RELEASES:
        st.markdown(f"**Version {version}** · {when}\n\n"
                    + "\n".join(f"- {change}" for change in changes))


def whats_new(key):
    """Small link that opens the list of changes. Never opens on its own."""
    if st.button(f"What's new in version {changelog.VERSION}", key=key, type="tertiary",
                 icon=":material/new_releases:"):
        _whats_new_dialog()


def style(chart, height=320):
    """Dark styling for every Altair chart in the app."""
    return (
        chart.properties(height=height, background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=GRID,
                        domainColor=GRID, tickColor=GRID, labelFontSize=12,
                        titleFontSize=12, titleFontWeight="normal")
        .configure_legend(labelColor=LIGHT, titleColor=MUTED, labelFontSize=12,
                          orient="bottom", title=None, columns=4, labelLimit=200)
        .configure_text(color=LIGHT)
    )


def show(chart, height=320):
    st.altair_chart(style(chart, height), width="stretch", theme=None)


SHORT_NAMES = {
    "China Aerospace Science and Technology Corporation": "CASC",
    "China Aerospace Science and Industry Corporation": "CASIC",
    "Russian Federal Space Agency (ROSCOSMOS)": "Roscosmos",
    "Russian Aerospace Defence Forces": "Russian Aerospace Defence",
    "National Aeronautics and Space Administration": "NASA",
    "Indian Space Research Organization": "ISRO",
    "Japan Aerospace Exploration Agency": "JAXA",
    "Mitsubishi Heavy Industries": "MHI",
    "Khrunichev State Research and Production Space Center": "Khrunichev",
}


def short(name):
    return SHORT_NAMES.get(name, name)


SHORT_PLACES = {
    "Cape Canaveral SFS, FL, USA": "Cape Canaveral",
    "Kennedy Space Center, FL, USA": "Kennedy Space Center",
    "Vandenberg SFB, CA, USA": "Vandenberg",
    "Jiuquan Satellite Launch Center, People's Republic of China": "Jiuquan",
    "Xichang Satellite Launch Center, People's Republic of China": "Xichang",
    "Taiyuan Satellite Launch Center, People's Republic of China": "Taiyuan",
    "Wenchang Space Launch Site, People's Republic of China": "Wenchang",
    "Plesetsk Cosmodrome, Russian Federation": "Plesetsk",
    "Baikonur Cosmodrome, Republic of Kazakhstan": "Baikonur",
    "Vostochny Cosmodrome, Siberia, Russian Federation": "Vostochny",
    "Svobodny Cosmodrome, Russian Federation": "Svobodny",
    "Guiana Space Centre, French Guiana": "French Guiana",
    "Rocket Lab Launch Complex 1, Mahia Peninsula, New Zealand": "Mahia, New Zealand",
    "Wallops Flight Facility, Virginia, USA": "Wallops",
    "SpaceX Starbase, TX, USA": "Starbase",
    "Ronald Reagan Ballistic Missile Defense Test Site, Kwajalein Atoll, Marshall Islands":
        "Kwajalein Atoll",
    "Interarmy Special Vehicles Test Centre, French Algeria": "Hammaguir, Algeria",
    "Sea Launch platform, Pacific": "Sea Launch platform, Pacific",
    "Submarine, Barents Sea": "Submarine, Barents Sea",
    "Offshore platform, South Korea": "Offshore platform, South Korea",
}


def short_place(name):
    """Short name for a launch site: its own name without the region and country."""
    return SHORT_PLACES.get(name) or name.split(",")[0].strip()


WHOLE_MARKET = "Whole market"
NEUTRAL = [BLUE, LIGHT, "#3FB68B", "#C38BFF", "#E46F6F", "#7D8B99", "#F7D774"]  # no amber


def unit_providers(lens):
    return _unit_providers(lens, data.version())


@st.cache_data(max_entries=10, show_spinner=False)
def _unit_providers(lens, snapshot):
    """Map each vehicle (family or configuration) to the provider of its latest launch.

    Latest rather than most frequent, so Proton shows its current operator
    rather than the Soviet program that flew it for decades.
    """
    launches = data.table("fct_launches")[["vehicle_key", "provider_key", "launched_at"]]
    vehicles = data.table("dim_vehicle")[["vehicle_key", "family_name"]]
    providers = data.table("dim_provider")[["provider_key", "provider_name"]]
    df = launches.merge(vehicles, on="vehicle_key").merge(providers, on="provider_key")
    unit = "family_name" if lens == "family" else "vehicle_key"
    latest = df.sort_values("launched_at").drop_duplicates(unit, keep="last")
    return dict(zip(latest[unit].astype(str), latest["provider_name"].map(short)))


OUTCOMES = {"success": "Success", "failure": "Failure", "partial_failure": "Partial failure"}


def orbital_launches():
    """Every orbital attempt with a known outcome, oldest first, with readable names."""
    return _orbital_launches(data.version())


@st.cache_data(max_entries=2, show_spinner=False)
def _orbital_launches(snapshot):
    df = data.table("fct_launches")
    df = df[(df["scope_class"] == "orbital") & df["is_outcome_known"]]
    names = data.table("dim_provider").set_index("provider_key")["provider_name"].map(short)
    families = data.table("dim_vehicle").set_index("vehicle_key")["family_name"]
    success = df["is_success"].fillna(False).astype(bool)
    partial = df["status_name"].fillna("").str.contains("partial", case=False)
    outcome = pd.Series("failure", index=df.index).mask(partial, "partial_failure") \
        .mask(success, "success")
    return pd.DataFrame({
        "launch_id": df["launch_id"], "launch_name": df["launch_name"],
        "launched_at": df["launched_at"], "year": df["launched_at"].dt.year,
        "provider": df["provider_key"].map(names), "family": df["vehicle_key"].map(families),
        "outcome": outcome}).sort_values("launched_at").reset_index(drop=True)


def a_year_earlier(moment):
    """Same date in the previous year, to compare a year in progress fairly."""
    return moment - pd.DateOffset(years=1)


def success_streaks(launches):
    """For each launch, how many successes in a row there had been up to and including it."""
    ok = launches["outcome"] == "success"
    return launches.assign(streak=ok.groupby((~ok).cumsum()).cumsum().astype(int))


def provider_of(lens, unit_key):
    return unit_providers(lens).get(str(unit_key))


def focus_picker():
    """Shared 'Focus provider' selector. Neutral by default, kept across pages and in the URL."""
    share = data.table("mart_market_share_yearly")
    names = (share.assign(name=share["provider_name"].map(short))
                  .groupby("name")["attempts"].sum().sort_values(ascending=False).index.tolist())
    options = [WHOLE_MARKET] + sorted(names)

    current = st.session_state.get("focus_provider") or st.query_params.get("provider", WHOLE_MARKET)
    if current not in options:
        current = WHOLE_MARKET

    choice = st.selectbox(
        "Focus provider", options, index=options.index(current),
        help="Highlight one provider across every page. Whole market highlights no one.")
    st.session_state["focus_provider"] = choice
    if choice == WHOLE_MARKET:
        st.query_params.pop("provider", None)
        return None
    st.query_params["provider"] = choice
    return choice


def open_vehicle_on_click(event, names, lens):
    """Open the vehicle page for the row clicked in a table."""
    rows = event.selection.rows if event else []
    if rows:
        st.switch_page("views/vehicle.py",
                       query_params={"vehicle": names[rows[0]], "lens": lens})


def pct(x, digits=1):
    return "n/a" if x is None or x != x else f"{x * 100:.{digits}f}%"


def pts(x):
    return "n/a" if x is None or x != x else f"{x * 100:+.1f} pts"
