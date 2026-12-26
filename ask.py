"""Ask the data: a small keyword parser (no AI model, no API key). It refuses words it does not know."""
import re
CITIES = {"bengaluru":"Bengaluru","bangalore":"Bengaluru","blr":"Bengaluru","mumbai":"Mumbai","bombay":"Mumbai",
          "gurugram":"Gurugram","gurgaon":"Gurugram","hyderabad":"Hyderabad","hyd":"Hyderabad"}
# order matters: longer phrases first
METRICS = [("net gmv","Net GMV (Rs)", lambda x: (x.gmv-x.refund).sum()),
    ("refund rate","Refund rate (%)", lambda x: 100*x.refund.sum()/x.gmv.sum()),
    ("on time|ontime","On-time (%)", lambda x: 100*x.on_time.mean()),
    ("repeat rate|repeat","Repeat rate (%)", lambda x: 100*(x.groupby("customer_id").size()>=2).mean()),
    ("aov|average order value","AOV (Rs)", lambda x: x.gmv.mean()),
    ("margin","Margin per order (Rs)", lambda x: x.cm.mean()),
    ("gmv","GMV (Rs)", lambda x: x.gmv.sum()),
    ("orders|order","Delivered orders", len)]
FILLER = set("what is are the of for in on a an show me give tell how many much total by city cities each wise per since launch "
             "all and vs versus compare delivery delivered at during group kya hai hain ka ki ke me mein kitna kitne kitni batao dikhao".split())

def answer(question, d):
    """Returns (message, table_rows or None). d = the orders table."""
    q = " " + re.sub(r"[^a-z0-9 ]", " ", question.lower()) + " "
    found = {}
    def take(pattern, key, value):
        nonlocal q
        if re.search(rf" (?:{pattern})(?= )", q):
            found.setdefault(key, []).append(value)
            q = re.sub(rf" (?:{pattern})(?= )", " ", q)
    for pat, name, fn in METRICS: take(pat, "metric", (name, fn))
    for k, v in CITIES.items(): take(k, "city", v)
    take("night|raat", "period", "Night"); take("day|din", "period", "Day")
    take("free", "group", "free_delivery"); take("control", "group", "control")
    by_city = bool(re.search(r" (by city|city wise|each city|cities) ", q))
    all_weeks = " all " in q and " since " not in q
    unknown = [w for w in q.split() if w not in FILLER]
    if unknown: return (f"I don't understand: {', '.join(unknown)}. Try: night AOV in Mumbai, or margin by city at night.", None)
    metrics = found.get("metric", [])
    if len(metrics) > 1: metrics = [m for m in metrics if m[0] != "Delivered orders"]
    if len(metrics) != 1: return ("Ask about one measure: orders, GMV, net GMV, AOV, margin, repeat rate, on-time or refund rate.", None)
    name, fn = metrics[0]
    x = d if all_weeks else d[d.week >= "2026-09-28"]
    for key, col in [("city","city"), ("group","grp")]:
        if key in found: x = x[x[col].isin(found[key])]
    if "period" in found: x = x[x.is_night.isin([p == "Night" for p in found["period"]])]
    if x.empty: return ("No orders match that question.", None)
    x = x.assign(period=x.is_night.map({True: "Night", False: "Day"}))
    keys = (["city"] if by_city or len(found.get("city", [])) > 1 else []) + \
           (["period"] if len(found.get("period", [])) > 1 else []) + (["grp"] if len(found.get("group", [])) > 1 else [])
    groups = x.groupby(keys) if keys else [((), x)]
    rows = [{**{k: v for k, v in zip(keys, g)}, name: round(float(fn(part)), 2)} for g, part in groups]
    scope = ["all 16 weeks" if all_weeks else "since 28 Sep"] + found.get("period", []) + found.get("city", []) + found.get("group", [])
    return (f"{name}, {', '.join(scope)}. Delivered orders after cleaning.", rows)
