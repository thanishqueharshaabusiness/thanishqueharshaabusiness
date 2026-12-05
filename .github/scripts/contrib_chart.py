"""Draw a recent contribution heatmap (light + dark SVG) from the GitHub GraphQL API."""
import datetime as dt
import json
import os
import sys
import urllib.request

USER = os.environ.get("GH_USER", "thanishqueharshaabusiness")
TOKEN = os.environ["GH_TOKEN"]
OUT = sys.argv[1] if len(sys.argv) > 1 else "dist"
WEEKS = int(os.environ.get("CHART_WEEKS", "13"))

today = dt.date.today()
end = today
start = end - dt.timedelta(days=end.isoweekday() % 7) - dt.timedelta(weeks=WEEKS - 1)

query = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
  contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{
    date contributionCount contributionLevel weekday}}}}}}"""
body = json.dumps({"query": query, "variables": {
    "login": USER,
    "from": f"{start}T00:00:00Z",
    "to": f"{end}T23:59:59Z",
}}).encode()
req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
    "Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"})
data = json.load(urllib.request.urlopen(req))
weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
days = [d for w in weeks for d in w["contributionDays"]]

total = sum(d["contributionCount"] for d in days)
active = sum(1 for d in days if d["contributionCount"] > 0)
best = max(days, key=lambda d: d["contributionCount"])

longest = run = 0
for d in days:
    run = run + 1 if d["contributionCount"] > 0 else 0
    longest = max(longest, run)
current = 0
for d in reversed(days):
    if d["contributionCount"] > 0:
        current += 1
    elif d["date"] == str(today):
        continue
    else:
        break

LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
THEMES = {
    "light": dict(bg="#F8F6F1", border="#0D1F3C", text="#0D1F3C", muted="#6B7A8D", accent="#F97316",
                  cells=["#E8E6E0", "#FED7AA", "#FDBA74", "#FB923C", "#EA580C"]),
    "dark": dict(bg="#0D1F3C", border="#24354F", text="#FFFFFF", muted="#8792A6", accent="#F97316",
                 cells=["#1B2A45", "#7A3A16", "#B4541D", "#F28A3C", "#FDBA74"]),
}

CELL, GAP = (44, 8) if WEEKS <= 13 else (22, 5)
STEP = CELL + GAP
LEFT, TOP = 74, 96
W = LEFT + len(weeks) * STEP + 40
H = TOP + 7 * STEP + 120
FONT = "'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def build(t):
    out = []
    months = []
    for x, w in enumerate(weeks):
        first = w["contributionDays"][0]["date"]
        m = dt.date.fromisoformat(first)
        if x == 0 or m.day <= 7:
            if not months or months[-1][1] != m.strftime("%b"):
                months.append((x, m.strftime("%b")))
        for d in w["contributionDays"]:
            i = len(out)
            fill = t["cells"][LEVEL[d["contributionLevel"]]]
            out.append(
                f'<rect x="{LEFT + x * STEP}" y="{TOP + d["weekday"] * STEP}" width="{CELL}" height="{CELL}" '
                f'rx="{6 if CELL > 30 else 4}" fill="{fill}" style="animation-delay:{x * 0.04:.3f}s">'
                f'<title>{d["contributionCount"]} contributions on {d["date"]}</title></rect>')
    labels = "".join(
        f'<text x="{LEFT + x * STEP}" y="{TOP - 14}" class="m">{name}</text>' for x, name in months if x < len(weeks) - 1)
    wd = "".join(
        f'<text x="{LEFT - 14}" y="{TOP + i * STEP + CELL / 2 + 5:.0f}" class="m" text-anchor="end">{n}</text>'
        for i, n in ((1, "Mon"), (3, "Wed"), (5, "Fri")))
    best_day = dt.date.fromisoformat(best["date"]).strftime("%b %-d")
    stats = [
        (f"{total:,}", "contributions"),
        (str(active), "active days"),
        (str(current), "current streak"),
        (str(longest), "longest streak"),
        (str(best["contributionCount"]), f"best day ({best_day})"),
    ]
    sy = TOP + 7 * STEP + 52
    colw = (W - 2 * 40) / len(stats)
    stat_svg = "".join(
        f'<text x="{40 + colw * i + colw / 2:.1f}" y="{sy}" class="n" text-anchor="middle">{esc(v)}</text>'
        f'<text x="{40 + colw * i + colw / 2:.1f}" y="{sy + 24}" class="l" text-anchor="middle">{esc(lbl)}</text>'
        for i, (v, lbl) in enumerate(stats))
    legend_x = W - 40 - 5 * (14 + 4) - 44
    legend = (f'<text x="{legend_x - 8}" y="{50}" class="m" text-anchor="end">Less</text>' +
              "".join(f'<rect x="{legend_x + i * 18}" y="39" width="14" height="14" rx="3" fill="{c}"/>'
                      for i, c in enumerate(t["cells"])) +
              f'<text x="{legend_x + 5 * 18 + 4}" y="{50}" class="m">More</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{total} contributions in the last {round(WEEKS / 4.33)} months">
<style>
.m{{font:500 13px {FONT};fill:{t["muted"]}}}
.h{{font:700 20px {FONT};fill:{t["text"]}}}
.k{{font:600 12px {MONO};fill:{t["accent"]};letter-spacing:.12em}}
.n{{font:800 28px {FONT};fill:{t["accent"]}}}
.l{{font:500 12px {MONO};fill:{t["muted"]};letter-spacing:.04em;text-transform:uppercase}}
rect[style]{{opacity:0;animation:pop .45s ease-out forwards}}
@keyframes pop{{from{{opacity:0;transform-box:fill-box;transform-origin:center;transform:scale(.4)}}to{{opacity:1;transform-box:fill-box;transform-origin:center;transform:scale(1)}}}}
@media (prefers-reduced-motion:reduce){{rect[style]{{animation:none;opacity:1}}}}
</style>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1.5"/>
<text x="40" y="38" class="k">LAST {round(WEEKS / 4.33)} MONTHS</text>
<text x="40" y="62" class="h">{total:,} contributions since {start.strftime("%b %-d, %Y")}</text>
{legend}
{labels}{wd}
{"".join(out)}
<line x1="40" x2="{W - 40}" y1="{sy - 38}" y2="{sy - 38}" stroke="{t["border"]}" stroke-opacity=".35"/>
{stat_svg}
</svg>
'''


os.makedirs(OUT, exist_ok=True)
for name, theme in THEMES.items():
    with open(os.path.join(OUT, f"contributions-{name}.svg"), "w") as f:
        f.write(build(theme))
print(f"{total} contributions, {active} active days, streak {current}/{longest}, best {best['contributionCount']}")
