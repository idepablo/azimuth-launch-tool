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


ui.start_with("map_year", param_year())
ui.start_with("map_count", "All years up to it" if st.query_params.get("count") == "all"
              else "That year")


def step(by):
    st.session_state["map_year"] = min(max(st.session_state["map_year"] + by, first_year),
                                       last_year)


c1, c2 = st.columns([1, 1])
with c1:
    focus = ui.focus_picker()
with c2:
    mode = st.segmented_control(
        "Count", ["That year", "All years up to it"], key="map_count",
        help="That year: launches in the selected year only. All years up to it: the running "
             "total since 1957.") or "That year"
year = st.slider("Year", first_year, last_year, key="map_year")
# one year is a few pixels on a phone, so there are buttons for single steps
with st.container(horizontal=True):
    st.button("Year before", icon=":material/chevron_left:", on_click=step, args=(-1,),
              disabled=year == first_year)
    st.button("Year after", icon=":material/chevron_right:", on_click=step, args=(1,),
              disabled=year == last_year)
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
# on a phone the map comes right under the year, so it is in view while the year moves,
# and it needs less height because it is only as wide as the screen
phone = "Mobi" in (st.context.headers.get("User-Agent") or "")
first, second = st.container(), st.container()
map_area, figures = (first, second) if phone else (second, first)
m1, m2, m3 = figures.columns(3)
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

# ---- map -------------------------------------------------------------------------
# circle area is proportional to launches, on one scale for every year, so that
# years can be compared; the running total needs a scale of its own
biggest = (places.groupby("place")["attempts"].sum().max() if total
           else places.groupby(["place", "launch_year"])["attempts"].sum().max())
size = alt.Scale(domain=[0, int(biggest)], range=[0, 700 if phone else 2600])
order = list(REGIONS)

land = alt.Chart(alt.InlineData(values=LAND, format=alt.TopoDataFormat(
    type="topojson", feature="land"))).mark_geoshape(fill="#1C2530", stroke="#33404F",
                                                     strokeWidth=0.6, tooltip=None)
tips = [alt.Tooltip("place:N", title="Place"), alt.Tooltip("attempts:Q", title="Attempts", format=","),
        alt.Tooltip("successes:Q", title="Successes", format=",")]
points = alt.Chart(by_place)
# tapping or clicking near a circle picks that place; its details show below the map
pick = alt.selection_point(name="place", fields=["place"], on="click", nearest=True, empty=False)
outline = {"stroke": alt.condition(pick, alt.value("#FFFFFF"), alt.value("transparent"))}
if focus:
    everyone = points.mark_circle(color=ui.MUTED, opacity=0.25, strokeWidth=2).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("attempts:Q", scale=size, legend=None), tooltip=tips,
        **outline).add_params(pick)
    own = alt.Chart(by_place[by_place["focus_attempts"] > 0]).mark_circle(
        color=ui.AMBER, opacity=0.8, stroke=ui.AMBER, strokeWidth=1.5).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("focus_attempts:Q", scale=size, legend=None),
        tooltip=[alt.Tooltip("place:N", title="Place"),
                 alt.Tooltip("focus_attempts:Q", title=f"{focus} attempts", format=","),
                 alt.Tooltip("attempts:Q", title="All providers", format=",")])
    chart = alt.layer(land, everyone, own)
else:
    circles = points.mark_circle(opacity=0.7, strokeWidth=2).encode(
        longitude="longitude:Q", latitude="latitude:Q",
        size=alt.Size("attempts:Q", scale=size, legend=None),
        color=alt.Color("region:N", scale=alt.Scale(domain=order, range=list(REGIONS.values()))),
        tooltip=tips, **outline).add_params(pick)
    chart = alt.layer(land, circles)

map_area.subheader(f"Orbital launches, {when}")
event = map_area.altair_chart(ui.style(chart.project(type="equalEarth"), 230 if phone else 480),
                              width="stretch", theme=None, key="map_chart", on_select="rerun",
                              selection_mode="place")
chosen = event.selection.get("place") or []
if chosen:  # kept while the year changes, to follow one place through time
    st.session_state["map_place"] = chosen[0]["place"]
place = st.session_state.get("map_place")
if place:
    here = picked[picked["place"] == place]
    if here.empty:
        map_area.markdown(f"**{place}:** no orbital attempts, {when}.")
    else:
        who = here.groupby("provider")["attempts"].sum().sort_values(ascending=False)
        listed_who = ", ".join(f"{p} {a:,}" for p, a in who.head(4).items())
        others = f" and {who.iloc[4:].sum():,} by others" if len(who) > 4 else ""
        count, ok = int(here["attempts"].sum()), int(here["successes"].sum())
        map_area.markdown(f"**{place}, {when}:** {count:,} attempt{'s' if count != 1 else ''}, {ok:,} "
                    f"successful. {listed_who}{others}.")
else:
    map_area.markdown("Tap or click a circle to see who launched from there.")
map_area.caption("Bigger circle, more launches. "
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
