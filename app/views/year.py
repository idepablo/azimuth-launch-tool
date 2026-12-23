"""Year in Review: what happened in one year of orbital launches, plus all-time records."""
import altair as alt
import pandas as pd
import streamlit as st

import data
import ui

ui.header("Year in Review", "One year of orbital launches: the totals, the new rockets, the "
          "milestones and the failures.")

launches = ui.orbital_launches()
as_of = launches["launched_at"].max()
years = sorted(launches["year"].unique(), reverse=True)
latest = int(years[0])

# near the end of a year its own review is the interesting one; early on, the last full year is
default = latest if as_of.month >= 11 else latest - 1
try:
    wanted = int(st.query_params.get("year"))
except (TypeError, ValueError):
    wanted = default
ui.start_with("review_year", wanted if wanted in years else default)
year = st.selectbox("Year", years, key="review_year",
                    format_func=lambda y: f"{y} (to date)" if y == latest else str(y))
st.query_params["year"] = str(year)
in_progress = year == latest

this = launches[launches["year"] == year]
before = launches[launches["year"] < year]
previous = launches[launches["year"] == year - 1]
versus = str(year - 1)
if in_progress:
    cutoff = ui.a_year_earlier(as_of)
    previous = previous[previous["launched_at"] <= cutoff]
    versus = cutoff.strftime("%d %b %Y")

n, good = len(this), int((this["outcome"] == "success").sum())
misses = this[this["outcome"] != "success"]
by_provider = this["provider"].value_counts()
start = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
end = as_of if in_progress else pd.Timestamp(year=year + 1, month=1, day=1, tz="UTC")
hours = (end - start).total_seconds() / 3600 / n


def pace(h):
    return f"{h:.0f} hours" if h < 72 else f"{h / 24:.0f} days"


def names(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def day(t):
    return f"{t.day} {t.strftime('%b')}"


# ---- key figures ------------------------------------------------------------------
c1, c2, c3, c4 = st.columns([1, 1, 1.6, 1])  # room for long provider names
c1.metric("Orbital attempts", f"{n:,}",
          delta=f"{n - len(previous):+,} vs {versus}" if len(previous) else None)
c2.metric("Success rate", ui.pct(good / n))
c2.caption(f"{good} of {n} fully successful")
c3.metric("Busiest provider", by_provider.index[0])
c3.caption(f"{by_provider.iloc[0]} attempts, {ui.pct(by_provider.iloc[0] / n, 0)} of the total")
c4.metric("One launch every", pace(hours))
c4.caption("on average" + (" so far" if in_progress else ""))
if in_progress:
    st.caption(f"{year} is still in progress. Data through {ui.data_as_of()}.")

# ---- month by month -----------------------------------------------------------------
left, right = st.columns([3, 2], gap="large")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
with left:
    st.subheader("Month by month")
    full_previous = launches[launches["year"] == year - 1]
    monthly = pd.DataFrame({
        "month": MONTHS,
        "attempts": [int((this["launched_at"].dt.month == m).sum()) for m in range(1, 13)],
        "last_year": [int((full_previous["launched_at"].dt.month == m).sum())
                      for m in range(1, 13)]})
    x = alt.X("month:N", sort=MONTHS, title=None, axis=alt.Axis(labelAngle=0))
    tips = [alt.Tooltip("month:N", title="Month"), alt.Tooltip("attempts:Q", title=str(year)),
            alt.Tooltip("last_year:Q", title=str(year - 1))]
    bars = alt.Chart(monthly).mark_bar(color=ui.BLUE, cornerRadiusEnd=2).encode(
        x=x, y=alt.Y("attempts:Q", title="Attempts", axis=alt.Axis(tickMinStep=1)), tooltip=tips)
    ticks = alt.Chart(monthly).mark_tick(color=ui.AMBER, thickness=3, width=26).encode(
        x=x, y="last_year:Q", tooltip=tips)
    has_previous = len(full_previous) > 0
    ui.show(bars + ticks if has_previous else bars, 300)
    if has_previous:
        st.caption(f"Bars: {year}. Amber marks: the same month in {year - 1}.")

with right:
    st.subheader("Top providers")
    was = previous["provider"].value_counts()
    top = by_provider.head(8).rename_axis("provider").reset_index(name="attempts")
    top["change"] = [int(a - was.get(p, 0)) for p, a in zip(top["provider"], top["attempts"])]
    st.dataframe(top, hide_index=True, width="stretch", column_config={
        "provider": st.column_config.TextColumn("Provider"),
        "attempts": st.column_config.NumberColumn("Attempts"),
        "change": st.column_config.NumberColumn(f"vs {versus}", format="%+d")})

# ---- what was new ---------------------------------------------------------------------
maturation = data.table("mart_maturation")
flights = maturation[maturation["lens"] == "family"]
left, right = st.columns(2, gap="large")

with left:
    st.subheader("New rockets")
    debuts = flights[(flights["flight_number"] == 1) & (flights["launched_at"].dt.year == year)] \
        .sort_values("launched_at")
    if debuts.empty:
        st.markdown("No rocket made its first orbital flight.")
    else:
        worked = int((debuts["outcome"] == "success").sum())
        st.markdown(f"{len(debuts)} made {'its' if len(debuts) == 1 else 'their'} first orbital "
                    f"flight, and {worked} succeeded.")
        st.dataframe(
            debuts.assign(
                provider=debuts["launch_id"].map(launches.set_index("launch_id")["provider"]),
                result=debuts["outcome"].map(ui.OUTCOMES))[
                ["launched_at", "unit_name", "provider", "result"]],
            hide_index=True, width="stretch", column_config={
                "launched_at": st.column_config.DateColumn("Date", format="D MMM"),
                "unit_name": st.column_config.TextColumn("Rocket"),
                "provider": st.column_config.TextColumn("Provider"),
                "result": st.column_config.TextColumn("Result")})

with right:
    st.subheader("Milestones")
    points = []
    first_attempt = launches.groupby("provider")["year"].min()
    newcomers = sorted(first_attempt[first_attempt == year].index)
    if newcomers and year > launches["year"].min():
        points.append(f"First orbital attempt: {names(newcomers)}.")
    sites = data.table("mart_launch_map")
    sites = sites[sites["place_type"] == "site"].groupby("place_name")["launch_year"].min()
    opened = sorted(ui.short_place(s) for s in sites[sites == year].index)
    if opened:
        points.append(f"First orbital launch from {names(opened)}.")
    for level, label in ((0.8, "80%"), (0.9, "90%")):
        reached = flights[flights["reliability_lower_95"] >= level].sort_values("flight_number") \
            .drop_duplicates("unit_key")
        reached = reached[reached["launched_at"].dt.year == year]
        for r in reached.sort_values("launched_at").itertuples():
            points.append(f"{r.unit_name} proved {label} reliability for the first time, at "
                          f"flight {r.flight_number} ({day(r.launched_at)}).")
    round_numbers = flights[(flights["launched_at"].dt.year == year)
                            & (flights["flight_number"].isin([50, 100])
                               | ((flights["flight_number"] % 100 == 0)))]
    for r in round_numbers.sort_values("launched_at").itertuples():
        points.append(f"{r.unit_name} flew its {r.flight_number}th orbital flight "
                      f"({day(r.launched_at)}).")

    # all-time market records broken in the year
    if len(before):
        if n > before["year"].value_counts().max():
            points.append(f"Most orbital attempts in a year up to then: {n}, up from "
                          f"{before['year'].value_counts().max()}.")
        month_now = this["launched_at"].dt.month.value_counts()
        month_before = before.groupby([before["year"], before["launched_at"].dt.month]).size().max()
        if month_now.max() > month_before:
            points.append(f"Busiest month up to then: {month_now.max()} attempts in "
                          f"{MONTHS[month_now.idxmax() - 1]}, up from {month_before}.")
        rocket_now = this["family"].value_counts()
        rocket_before = before.groupby(["year", "family"]).size().max()
        if rocket_now.max() > rocket_before:
            points.append(f"Most flights by one rocket in a year up to then: {rocket_now.index[0]} "
                          f"with {rocket_now.max()}, up from {rocket_before}.")
        running = ui.success_streaks(launches[launches["year"] <= year])
        best_before = running.loc[running["year"] < year, "streak"].max()
        best_now = running.loc[running["year"] == year, "streak"].max()
        if best_now > best_before:
            points.append(f"Longest run of successful launches up to then: {best_now} in a row, "
                          f"up from {best_before}.")
    st.markdown("\n".join(f"- {p}" for p in points) if points else "Nothing to list for this year.")
    st.caption("Proven reliability means the 95% lower bound; see Methodology.")

# ---- failures ----------------------------------------------------------------------------
st.subheader("Failures")
if misses.empty:
    st.markdown("Every attempt succeeded.")
else:
    partial = int((misses["outcome"] == "partial_failure").sum())
    st.markdown(f"{len(misses)} of {n} attempts were not fully successful"
                + (f", {partial} of them partial failures." if partial else "."))
    st.dataframe(
        misses.assign(result=misses["outcome"].map(ui.OUTCOMES))[
            ["launched_at", "launch_name", "provider", "result"]],
        hide_index=True, width="stretch", height=min(420, 38 + 35 * len(misses)), column_config={
            "launched_at": st.column_config.DateColumn("Date", format="D MMM"),
            "launch_name": st.column_config.TextColumn("Launch"),
            "provider": st.column_config.TextColumn("Provider"),
            "result": st.column_config.TextColumn("Result")})

# ---- all-time records ---------------------------------------------------------------------
st.divider()
st.subheader("All-time records")
st.caption(f"Every orbital launch from {launches['year'].min()} to {ui.data_as_of()}, whichever "
           "year is selected above.")

per_year = launches["year"].value_counts()
per_month = launches.groupby([launches["year"], launches["launched_at"].dt.month]).size()
(month_year, month), month_count = per_month.idxmax(), per_month.max()
rocket_year = launches.groupby(["family", "year"]).size()
streaks = ui.success_streaks(launches)
market = streaks.loc[streaks["streak"].idxmax()]
rocket_streaks = pd.concat([ui.success_streaks(g).assign(family=f)
                            for f, g in launches.groupby("family")])
rocket = rocket_streaks.loc[rocket_streaks["streak"].idxmax()]


def fastest(count):
    """The rocket that took least time from its first flight to flight number `count`."""
    first = flights[flights["flight_number"] == 1].set_index("unit_name")["launched_at"]
    nth = flights[flights["flight_number"] == count].set_index("unit_name")["launched_at"]
    took = (nth - first).dropna()
    return took.idxmin(), took.min().days / 365.25


# failures in a row from the first flight, for each rocket
opening = flights.sort_values("flight_number").groupby("unit_name")["outcome"].apply(
    lambda s: int((s == "success").cumsum().eq(0).sum()))
unlucky = opening[opening == opening.max()].index

records = [
    ("Busiest year", str(per_year.idxmax()), f"{per_year.max()} attempts"),
    ("Busiest month", f"{MONTHS[month - 1]} {month_year}", f"{month_count} attempts"),
    ("Most flights by one rocket in a year", f"{rocket_year.idxmax()[0]}, {rocket_year.idxmax()[1]}",
     f"{rocket_year.max()} flights"),
    ("Longest run of successes, all rockets", f"ended {market['launched_at']:%b %Y}",
     f"{market['streak']} in a row"),
    ("Longest run of successes, one rocket", rocket["family"],
     f"{rocket['streak']} in a row, through {rocket['launched_at']:%b %Y}"),
    ("Fastest to 50 flights", fastest(50)[0], f"{fastest(50)[1]:.1f} years"),
    ("Fastest to 100 flights", fastest(100)[0], f"{fastest(100)[1]:.1f} years"),
    ("Most flights before a first success", names(sorted(unlucky)),
     f"{opening.max()} without one"),
]
st.dataframe(pd.DataFrame(records, columns=["Record", "Holder", "Value"]), hide_index=True,
             width="stretch", height=38 + 35 * len(records))

ui.footer()
