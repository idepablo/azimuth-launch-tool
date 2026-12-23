"""Launch Map: where orbital launches happen, year by year since 1957."""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

import data
import ui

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
largest = 20 if phone else 34   # radius in pixels; circles keep their size when zooming in

# every place is always in the list, in the same order, so the map keeps its zoom and the
# picked circle when the year changes; places with no launches are drawn with no size
column = "focus_attempts" if focus else "attempts"
spots = places.groupby(keys, as_index=False)["attempts"].sum() \
    .sort_values("attempts", ascending=False)[keys].reset_index(drop=True)
spots = spots.merge(by_place.drop(columns=["region", "latitude", "longitude"]), on="place",
                    how="left").fillna({"attempts": 0, "successes": 0, "focus_attempts": 0})


def radius(values):
    size = largest * (values / biggest) ** 0.5
    return size.clip(lower=6 if phone else 5).where(values > 0, 0)


def rgb(color, alpha):
    return [int(color[k:k + 2], 16) for k in (1, 3, 5)] + [alpha]


# the circle tapped, if any; known before drawing, so the pop-up comes in the same run
state = st.session_state.get("map_chart") or {}
tapped = ((state.get("selection") or {}).get("objects") or {}).get("places") or []
place = tapped[0]["place"] if tapped else None
spots["radius"] = radius(spots[column])
spots["fill"] = [rgb(ui.AMBER if focus else REGIONS[r], 190) for r in spots["region"]]
spots["line"] = [[0, 0, 0, 0] if a == 0 else [255, 255, 255, 255] if p == place
                 else rgb("#0D1117", 160) for p, a in zip(spots["place"], spots[column])]

layers = []
if focus:  # everyone's launches behind, in gray
    layers.append(pdk.Layer(
        "ScatterplotLayer", id="everyone", get_position=["longitude", "latitude"],
        data=spots.assign(radius=radius(spots["attempts"]))[["longitude", "latitude", "radius"]],
        get_radius="radius", radius_units="'pixels'", get_fill_color=rgb(ui.MUTED, 70)))
layers.append(pdk.Layer(
    "ScatterplotLayer", id="places", pickable=True, get_position=["longitude", "latitude"],
    # places without launches are moved out of reach, or an invisible one could be picked
    data=spots.assign(latitude=spots["latitude"].where(spots[column] > 0, -85))[
        ["place", "longitude", "latitude", "radius", "fill", "line"]],
    get_radius="radius", radius_units="'pixels'", get_fill_color="fill", stroked=True,
    get_line_color="line", get_line_width=2, line_width_units="'pixels'"))


def popup_text(name):
    """What the pop-up says: total, successes and the providers with most launches."""
    here = picked[picked["place"] == name]
    if here.empty:
        return f"{name}\nNo orbital attempts\n{when}"
    who = here.groupby("provider")["attempts"].sum().sort_values(ascending=False)
    if focus in who.index:   # the focus provider first
        who = pd.concat([who[[focus]], who.drop(focus)])
    count, ok = int(here["attempts"].sum()), int(here["successes"].sum())
    lines = [name, f"{count:,} attempt{'s' if count != 1 else ''}, {ok:,} successful", ""]
    lines += [f"{p if len(p) <= 24 else p[:23] + '…'}  {a:,}" for p, a in who.head(4).items()]
    if len(who) > 4:
        lines.append(f"{len(who) - 4} more  {who.iloc[4:].sum():,}")
    return "\n".join(lines)


VIEWS = {  # latitude, longitude, zoom on a computer, zoom on a phone
    "World": (10, 28, 0.9, -0.65),
    "US": (33, -98, 3.0, 2.0),
    "Florida": (28.55, -80.85, 8.5, 8.0),
    "Russia": (54, 75, 2.2, 1.0),
    "China": (32, 112, 3.4, 2.7),
    "Japan and Korea": (35, 131, 4.2, 3.8),
}
map_area.subheader(f"Orbital launches, {when}")
zone = map_area.pills("Go to", list(VIEWS), key="map_zone", default="World",
                      label_visibility="collapsed") or "World"
lat, lon, zoom, phone_zoom = VIEWS[zone]
if phone and zone == "World":
    # the background map does not draw when the whole world has to fit a phone's width, so
    # the coastlines are drawn here (Natural Earth, public domain, from world-atlas)
    land = json.loads((Path(__file__).parent.parent / "assets" / "land.json").read_text())
    layers.insert(0, [pdk.Layer(
        "GeoJsonLayer", id="land", data=land, stroked=True, filled=True,
        get_fill_color=[120, 135, 150, 45], get_line_color=[130, 148, 166, 130],
        get_line_width=1, line_width_units="'pixels'")])
if place:
    spot = spots[spots["place"] == place].iloc[0]
    side = 1 if spot["longitude"] < lon else -1   # opens toward the middle of the map
    text = popup_text(place)
    # in a list of its own: Streamlit fades every layer that is not picked, except nested ones
    layers.append([pdk.Layer(
        "TextLayer", id="popup", data=[{"at": [spot["longitude"], spot["latitude"]], "text": text}],
        get_position="at", get_text="text", get_size=14, get_color=[230, 237, 243, 255],
        font_family="'Source Sans Pro, Helvetica, Arial, sans-serif'", line_height=1.35,
        character_set="'auto'",
        font_settings={"fontSize": 42},   # drawn at three times its size: sharp on phones
        get_text_anchor="'start'" if side > 0 else "'end'", get_alignment_baseline="'center'",
        get_pixel_offset=[int(side * (spot["radius"] + 20)), 0], background=True,
        get_background_color=[21, 27, 35, 245], get_border_color=[242, 163, 58, 255],
        get_border_width=1.5, background_padding=[12, 10], background_border_radius=8)])
map_area.pydeck_chart(
    pdk.Deck(layers=layers, map_style="dark",
             views=[pdk.View(type="MapView", controller={"scrollZoom": False, "dragRotate": False,
                                                         "touchRotate": False})],
             initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, min_zoom=-0.65, max_zoom=10,
                                              zoom=phone_zoom if phone else zoom),
             tooltip=False),
    height=300 if phone else 500, key="map_chart", on_select="rerun",
    selection_mode="single-object")
if not focus:
    map_area.markdown(" &nbsp; ".join(
        f'<span style="white-space:nowrap"><span style="color:{color}">&#9679;</span> {region}</span>'
        for region, color in REGIONS.items()), unsafe_allow_html=True)
map_area.markdown("Tap or click a circle to see who launched from there, and anywhere else to close it. "
                  "Pinch or double-tap to zoom, or use the buttons above the map.")
map_area.caption("Bigger circle, more launches. "
           + (f"{focus} in amber, all other launches in gray. " if focus else
              "Colors show who runs the site, so Baikonur, in Kazakhstan, counts with the Soviet "
              "Union and Russia. ")
           + "Air launches are placed at the "
           "base the aircraft flew from or near.")

order = list(REGIONS)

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
