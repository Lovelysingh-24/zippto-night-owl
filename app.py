import altair as alt, pandas as pd, streamlit as st
from ask import answer
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
NIGHT, DAY = "#8B83FF", "#FFB454"
st.markdown("""<style>
.block-container {padding-top: 3.5rem; max-width: 1280px;}
.brand {display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; padding:14px 20px; border-radius:10px;
        background:#181C33; border-left:5px solid #8B83FF; margin-bottom:18px; color:#E8EAF6;}
.brand b {font-size:1.15rem;} .brand span {color:#A7ADCB;}
h1 {font-size:2rem !important;} h3 {font-size:1.25rem !important;}
[data-testid="stMetric"] {background:#181C33;}
</style>""", unsafe_allow_html=True)

@st.cache_data
def load():
    d = pd.read_parquet("data/orders.parquet")
    d["band"] = pd.cut(d.hr, [-1,3,5,11,17,21,23], labels=["00-04 night","04-06","06-12","12-18","18-22","22-24"]).astype(str)
    d["week"] = pd.to_datetime(d.week).dt.strftime("%Y-%m-%d")
    d["period"] = d.is_night.map({True: "Night", False: "Day"})
    d["group"] = d.grp.map({"free_delivery": "Free delivery", "control": "Control"})
    return d
full = load()

def kpis(x):
    n = x.groupby("customer_id").size()
    return {"Orders": len(x), "GMV (Rs)": x.gmv.sum(), "AOV (Rs)": x.gmv.mean(), "Margin per order (Rs)": x.cm.mean(),
            "Repeat rate (%)": 100*(n >= 2).mean(), "On-time (%)": 100*x.on_time.mean()}
def fmt(k, v): return f"{v:,.0f}" if k in ("Orders", "GMV (Rs)") else f"{v:,.1f}"
colour = alt.Color("period:N", title=None, scale=alt.Scale(domain=["Night","Day"], range=[NIGHT, DAY]))

st.markdown('<div class="brand"><b>Zippto Night Operations</b><span>Data from 3 Aug to 22 Nov 2026</span></div>', unsafe_allow_html=True)
st.title("Night delivery loses money at today's volume and pricing")
st.markdown("**Recommendation:** end free night delivery, keep nights in Bengaluru and Mumbai, "
            "and trial fewer night stores in Gurugram and Hyderabad.")

d = full
st.sidebar.header("Filters")
if st.sidebar.toggle("Since launch only (from 28 Sep)", value=True): d = d[d.week >= "2026-09-28"]
for col, label in [("city","City"),("band","Hour band (IST)"),("week","Week starting"),("group","Experiment group")]:
    pick = st.sidebar.multiselect(label, sorted((d if col == "week" else full)[col].dropna().unique()), placeholder="All")
    if pick: d = d[d[col].isin(pick)]
st.sidebar.caption("Margin follows the cost sheet and excludes refunds.")

overview, economics, experiment, drill, forecast, habit, chat = st.tabs(["Overview", "Unit economics", "Free delivery test", "Drill-down", "Night forecast", "Day orders", "Ask the data"])
empty = d.empty
if empty:
    for tab in (overview, economics, drill): tab.info("No orders match these filters. Remove a filter to continue.")

if not empty:
    with overview:
        for c, (k, v) in zip([c for _ in range(2) for c in st.columns(3)], kpis(d).items()): c.metric(k, fmt(k, v), border=True)
        st.subheader("Night compared with day")
        st.dataframe(pd.DataFrame({p: {k: fmt(k, v) for k, v in kpis(x).items()} for p, x in d.groupby("period")}), width="stretch")
        metric = st.selectbox("Weekly trend", list(kpis(d)), index=3)
        t = pd.DataFrame([{"week": w, "period": p, metric: kpis(x)[metric]} for (w, p), x in d.groupby(["week","period"])])
        st.altair_chart(alt.Chart(t).mark_line(point=True).encode(x=alt.X("week:O", title="Week starting"),
                        y=alt.Y(f"{metric}:Q"), color=colour), width="stretch")
    with economics:
        st.subheader("From order value to margin, average per order (Rs)")
        cols = {"gmv":"GMV", "net_revenue":"Net revenue", "rider_cost":"Rider cost", "packaging":"Packaging",
                "store_cost":"Night store cost", "cm":"Margin"}
        st.dataframe(d.groupby("period")[list(cols)].mean().rename(columns=cols).T.round(1), width="stretch")
        st.subheader("Margin per order by hour band and city (Rs)")
        hb = d.pivot_table(index="band", columns="city", values="cm", aggfunc="mean").rename_axis("Hour band")
        st.dataframe(hb.round(1), width="stretch")
        st.subheader("Margin per order by city")
        m = d.groupby(["city","period"], as_index=False).cm.mean()
        st.altair_chart(alt.Chart(m).mark_bar().encode(x=alt.X("city:N", title=None, axis=alt.Axis(labelAngle=0)),
                        xOffset=alt.XOffset("period:N", sort=["Night","Day"]), y=alt.Y("cm:Q", title="Rs per order"),
                        color=colour, tooltip=["city","period",alt.Tooltip("cm", format=".1f")]), width="stretch")
    with drill:
        a, b, c = st.columns(3)
        city = a.selectbox("City", ["All"] + sorted(d.city.unique()))
        x = d if city == "All" else d[d.city == city]
        store = b.selectbox("Store", ["All"] + sorted(x.store_id.unique()))
        if store != "All": x = x[x.store_id == store]
        hour = c.selectbox("Hour", ["All"] + sorted(x.hr.unique().tolist()))
        if hour != "All": x = x[x.hr == hour]
        level = "city" if city == "All" else "store_id" if store == "All" else "hr" if hour == "All" else None
        if level: st.dataframe(pd.DataFrame({k: {m: fmt(m, v) for m, v in kpis(g).items()} for k, g in x.groupby(level)}).T.rename_axis({"city":"City","store_id":"Store","hr":"Hour"}[level]), width="stretch")
        st.caption("Up to 1,000 matching orders")
        names = {"order_id":"Order", "ts":"Time (IST)", "city":"City", "store_id":"Store", "gmv":"GMV", "refund":"Refund",
                 "net_revenue":"Net revenue", "rider_cost":"Rider cost", "store_cost":"Store cost", "cm":"Margin",
                 "on_time":"On time", "group":"Group"}
        rows = x[list(names)].head(1000).rename(columns=names)
        money = {c: st.column_config.NumberColumn(f"{c} (Rs)", format="%.1f") for c in ["GMV","Refund","Net revenue","Rider cost","Store cost","Margin"]}
        st.dataframe(rows, hide_index=True, column_config=money)
        st.download_button("Download these rows (CSV)", rows.to_csv(index=False), "zippto_orders.csv", "text/csv")

with experiment:
    st.caption("All assigned users since launch. Sidebar filters do not apply here.")
    users = {"Free delivery": 21098, "Control": 20902}
    night = full[(full.week >= "2026-09-28") & full.is_night]
    w = night.groupby(["week","group"]).size().unstack()
    for g in users: w[g] /= users[g]
    w["lift"] = 100*(w["Free delivery"]/w["Control"] - 1)
    a, b, c = st.columns(3)
    a.metric("Free vs control: night orders per user", "+14.9%", help="95% CI 10.0 to 19.7", border=True)
    b.metric("Free vs control: margin per night order", "Rs -24.5", help="95% CI -26.0 to -22.9", border=True)
    c.metric("Free vs control: total margin per user", "-2.0%", help="Before fixed store cost. 95% CI -3.7 to -0.3", border=True)
    st.dataframe(pd.DataFrame([
        ["Night conversion", "21.53%", "21.18%", "+0.35 pts (-0.43 to 1.14)", "0.38"],
        ["Night orders per user", "0.747", "0.650", "+0.097 (0.067 to 0.126)", "<0.001"],
        ["Night AOV (Rs)", "475.5", "474.5", "+1.0 (-4.2 to 6.2)", "0.71"],
        ["Margin per night order (Rs)", "-32.9", "-8.4", "-24.5 (-26.0 to -22.9)", "<0.001"]],
        columns=["Measure", "Free delivery", "Control", "Difference (95% CI)", "p value"]), hide_index=True, width="stretch")
    st.subheader("The lift in night orders faded to zero by week 8")
    st.altair_chart(alt.Chart(w.reset_index()).mark_bar(color=NIGHT).encode(x=alt.X("week:O", title="Week starting"),
                    y=alt.Y("lift:Q", title="Lift over control (%)"), tooltip=[alt.Tooltip("lift", format=".1f")]), width="stretch")

with forecast:
    st.caption("Next 28 nights. Assumes current pricing and stores. Sidebar filters do not apply here.")
    f = pd.read_csv("data/forecast.csv").melt("date", var_name="City", value_name="Night orders")
    st.altair_chart(alt.Chart(f).mark_line().encode(x=alt.X("date:T", title=None), y="Night orders:Q", color="City:N"), width="stretch")

with habit:
    st.caption("Do night users also order more by day? Sidebar filters do not apply here.")
    days = full[~full.is_night]
    post = days[days.week >= "2026-09-28"]
    st.subheader("Experiment: day orders per assigned user")
    n = post.group.value_counts()
    a, b = st.columns(2)
    a.metric("Free delivery", f"{n['Free delivery']/21098:.3f}", border=True)
    b.metric("Control", f"{n['Control']/20902:.3f}", border=True)
    st.write("Difference: +1.0% (95% CI -0.8 to 2.7). No detectable rise in day orders.")
    st.subheader("Day orders per user per week, before and after launch")
    adopters = set(full[(full.week >= "2026-09-28") & full.is_night].customer_id)
    rows = []
    for label, flag, users in [("Ordered at night", True, len(adopters)), ("Did not", False, 42000-len(adopters))]:
        sel = days[days.customer_id.isin(adopters) == flag]
        after = (sel.week >= "2026-09-28").sum()
        rows.append({"Users": label, "Before": round((len(sel)-after)/users/8, 3), "After": round(after/users/8, 3)})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.info("Users chose whether to order at night, so this comparison is descriptive and does not prove cause.")

with chat:
    st.subheader("Ask the data")
    st.caption("A keyword-based helper, not an AI model. Examples: night AOV in Mumbai / margin by city at night / refund rate night vs day")
    question = st.text_input("Your question")
    if question:
        message, result = answer(question, full)
        st.write(message)
        if result: st.dataframe(pd.DataFrame(result), hide_index=True)
