"""Launch Map: where orbital launches happen, year by year since 1957."""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import data
import ui

# coastlines: Natural Earth, public domain, packaged by world-atlas,
# with Antarctica removed (no launches, and it takes a fifth of the map)
LAND = json.loads((Path(__file__).parent.parent / "assets" / "land-110m.json").read_text())
REGIONS = {
    "United States": ui.BLUE,
    "Soviet Union and Russia": "#E46F6F",
    "China": "#F7D774",
    "Europe": "#3FB68B",
    "Everyone else": "#C38BFF",
}

ui.header("Launch Map", "Where orbital launches happen, from Sputnik in 1957 to today. Move the "
          "year to watch spaceflight spread.")

places = data.table("mart_launch_map")
places = places.assign(place=places["place_name"].map(ui.short_place),
                       provider=places["provider_key"].map(
                           data.table("dim_provider").set_index("provider_key")["provider_name"])
                       .map(ui.short))
first_year, last_year = int(places["launch_year"].min()), int(places["launch_year"].max())


def param_year():
    try:
        return min(max(int(st.query_params.get("year")), first_year), last_year)
    except (TypeError, ValueError):
        return last_year


c1, c2 = st.columns([1, 1])
with c1:
    focus = ui.focus_picker()
with c2:
    mode = st.segmented_control(
        "Count", ["That year", "All years up to it"],
        default="All years up to it" if st.query_params.get("count") == "all" else "That year",
        help="That year: launches in the selected year only. All years up to it: the running "
             "total since 1957.") or "That year"
year = st.slider("Year", first_year, last_year, param_year())
total = mode != "That year"
st.query_params.update({"year": str(year), "count": "all" if total else "year"})

picked = places[places["launch_year"] <= year] if total else places[places["launch_year"] == year]
keys = ["place", "region", "latitude", "longitude"]
by_place = picked.groupby(keys, as_index=False)[["attempts", "successes"]].sum()
if focus:
    mine = picked[picked["provider"] == focus].groupby("place")["attempts"].sum()
    by_place["focus_attempts"] = by_place["place"].map(mine).fillna(0).astype(int)
by_place = by_place.sort_values("attempts", ascending=False)

when = f"{first_year} to {year}" if total else (
    f"{year} (to date)" if year == last_year else str(year))

# ---- key figures -----------------------------------------------------------------
m1, m2, m3 = st.columns(3)
if focus:
    used = by_place[by_place["focus_attempts"] > 0].sort_values("focus_attempts", ascending=False)
    m1.metric(f"{focus} orbital attempts", f"{int(used['focus_attempts'].sum()):,}")
    m1.caption(f"All providers: {int(by_place['attempts'].sum()):,}")
    m2.metric(f"Places {focus} launched from", len(used))
    m2.caption(f"All providers: {len(by_place)}")
    m3.metric(f"{focus}'s busiest", used["place"].iloc[0] if len(used) else "none")
    if len(used):
        m3.caption(f"{int(used['focus_attempts'].iloc[0]):,} attempts")
elif len(by_place):
    m1.metric("Orbital attempts", f"{int(by_place['attempts'].sum()):,}")
    m1.caption(when)
    m2.metric("Places launched from", len(by_place))
    m2.caption("Sites, sea platforms and air launches")
    m3.metric("Busiest", by_place["place"].iloc[0])
    m3.caption(f"{int(by_place['attempts'].iloc[0]):,} attempts")

# on a phone the map is as wide as the screen allows, so it needs less height
phone = "Mobi" in (st.context.headers.get("User-Agent") or "")

# ---- map -------------------------------------------------------------------------
# circle area is proportional to launches, on one scale for every year, so that
# years can be compared; the running total needs a scale of its own
biggest = (places.groupby("place")["attempts"].sum().max() if total
           else places.groupby(["place", "launch_year"])["attempts"].sum().max())
size = alt.Scale(domain=[0, int(biggest)], range=[0, 700 if phone else 2600])
order = list(REGIONS)

land = alt.Chart(alt.InlineData(values=LAND, format=alt.TopoDataFormat(
    type="topojson", feature="land"))).mark_geoshape(fill="#1C2530", stroke="#33404F",
                                                     strokeWidth=0.6)
tips = [alt.Tooltip("place:N", title="Place"), alt.Tooltip("attempts:Q", title="Attempts", format=","),
        alt.Tooltip("successes:Q", title="Successes", format=",")]
points = alt.Chart(by_place)
if focus:
    everyone = points.mark_circle(color=ui.MUTED, opacity=0.25).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("attempts:Q", scale=size, legend=None), tooltip=tips)
    own = alt.Chart(by_place[by_place["focus_attempts"] > 0]).mark_circle(
        color=ui.AMBER, opacity=0.8, stroke=ui.AMBER, strokeWidth=1.5).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("focus_attempts:Q", scale=size, legend=None),
        tooltip=[alt.Tooltip("place:N", title="Place"),
                 alt.Tooltip("focus_attempts:Q", title=f"{focus} attempts", format=","),
                 alt.Tooltip("attempts:Q", title="All providers", format=",")])
    chart = alt.layer(land, everyone, own)
else:
    circles = points.mark_circle(opacity=0.7).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("attempts:Q", scale=size, legend=None),
        color=alt.Color("region:N", scale=alt.Scale(domain=order, range=list(REGIONS.values()))),
        tooltip=tips)
    chart = alt.layer(land, circles)

st.subheader(f"Orbital launches, {when}")
ui.show(chart.project(type="equalEarth"), 230 if phone else 480)
st.caption("Bigger circle, more launches. "
           + (f"{focus} in amber, all other launches in gray. " if focus else
              "Colors show who runs the site, so Baikonur, in Kazakhstan, counts with the Soviet "
              "Union and Russia. ")
           + "Air launches are placed at the "
           "base the aircraft flew from or near.")

# ---- through the years ------------------------------------------------------------
left, right = st.columns([3, 2], gap="large")
with left:
    st.subheader("Through the years")
    source = places[places["provider"] == focus] if focus else places
    yearly = source.groupby(["launch_year", "region"], as_index=False)["attempts"].sum()
    yearly["rank"] = yearly["region"].map(order.index)
    bars = alt.Chart(yearly).mark_bar().encode(
        x=alt.X("launch_year:Q", title=None, axis=alt.Axis(format="d"),
                scale=alt.Scale(domain=[first_year - 1, last_year + 1], nice=False)),
        y=alt.Y("attempts:Q", title="Attempts"),
        color=alt.Color("region:N", scale=alt.Scale(domain=order, range=list(REGIONS.values()))),
        order=alt.Order("rank:Q"),
        tooltip=[alt.Tooltip("launch_year:Q", title="Year", format="d"),
                 alt.Tooltip("region:N", title="Where"),
                 alt.Tooltip("attempts:Q", title="Attempts")])
    marker = alt.Chart(pd.DataFrame({"year": [year]})).mark_rule(
        color=ui.AMBER, strokeDash=[4, 3]).encode(x="year:Q")
    ui.show(bars + marker, 300)
    st.caption(f"{focus + ' only. ' if focus else ''}The dashed line marks {year}.")

with right:
    st.subheader(f"Busiest places, {when}")
    column = "focus_attempts" if focus else "attempts"
    listed = by_place[by_place[column] > 0].sort_values(column, ascending=False)
    if listed.empty:
        st.info(f"{focus or 'Nobody'} had no orbital attempts in {when}.")
    else:
        st.dataframe(
            listed[["place", column, "region"]], hide_index=True, width="stretch", height=320,
            column_config={"place": st.column_config.TextColumn("Place"),
                           column: st.column_config.NumberColumn("Attempts"),
                           "region": st.column_config.TextColumn("Run by")})

ui.footer()
