"""Draws profile/city-3d.svg: the last 12 months of contributions as an animated 3D city,
with stars, forks, repos, top languages, commits, PRs and streaks. Real data from the GitHub
GraphQL API. Standard library only.

Usage: GITHUB_TOKEN=... python3 scripts/city.py <github-user> <output.svg> [--accent "#d7ff3c"]
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.request

ACCENT = "#39ff6a"  # set with --accent

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    name
    login
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, after: $after) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount weekday date } }
      }
    }
  }
}
"""


def fetch(login, token):
    repos, after, user = [], None, None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"login": login, "after": after}}).encode()
        req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
            "Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-city"})
        data = json.load(urllib.request.urlopen(req, timeout=60))
        if data.get("errors"):
            raise SystemExit(f"GitHub API error: {data['errors']}")
        user = data["data"]["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    cc = user["contributionsCollection"]
    weeks = cc["contributionCalendar"]["weeks"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            size, color = langs.get(n, (0, e["node"]["color"] or "#8b949e"))
            langs[n] = (size + e["size"], color)
    days = [d for w in weeks for d in w["contributionDays"]]
    best, run = 0, 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    peak = max(days, key=lambda d: d["contributionCount"])
    return {
        "name": user["name"] or user["login"],
        "weeks": weeks,
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "forks": sum(r["forkCount"] for r in repos),
        "repos": user["repositories"]["totalCount"],
        "streak": best,
        "active": sum(1 for d in days if d["contributionCount"]),
        "peak": peak,
        "langs": sorted(langs.items(), key=lambda kv: -kv[1][0]),
    }


def level(cnt):
    return 0 if cnt == 0 else 1 if cnt < 3 else 2 if cnt < 6 else 3 if cnt < 10 else 4


FONT = 'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"'
MONO = 'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"'


def countup(x, y, value, begin, size, fill, anchor="start", weight=700, suffix=""):
    """Number that counts up from 0 to value. SMIL <set> swaps a few text frames."""
    steps = max(2, min(16, value + 1))
    out = []
    for k in range(steps):
        frac = 1 - (1 - k / (steps - 1)) ** 3  # ease out
        v = round(value * frac)
        t = begin + k * .07
        nxt = f'<set attributeName="opacity" to="0" begin="{t + .07:.2f}s"/>' if k < steps - 1 else ""
        out.append(f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" opacity="0">'
                   f'{v:,}{suffix}<set attributeName="opacity" to="1" begin="{t:.2f}s"/>{nxt}</text>')
    return "".join(out)


def appear(inner, begin, dy=14):
    return (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur=".5s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 {dy}" to="0 0" begin="{begin:.2f}s" dur=".5s" fill="freeze"/>{inner}</g>')


def render(d):
    W, H = 1200, 720
    weeks = d["weeks"]
    n = len(weeks)
    wx, wy, dx, dy = 11.2, 6.5, -11.2, 6.5  # one week step, one weekday step (isometric)
    ox, oy, HMAX = 236, 254, 118
    mx = max(c["contributionCount"] for w in weeks for c in w["contributionDays"]) or 1
    cells = [(c, day["weekday"], day["contributionCount"], day["date"]) for c, w in enumerate(weeks) for day in w["contributionDays"]]
    cells.sort(key=lambda e: (e[0] + e[1], e[0]))

    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '<defs>'
        '<radialGradient id="sky" cx="32%" cy="22%" r="92%">'
        '<stop offset="0" stop-color="#0f1e13"/>'
        '<stop offset=".55" stop-color="#070c08"/>'
        '<stop offset="1" stop-color="#030504"/>'
        '</radialGradient>'
        '<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">'
        '<rect width="4" height="1" fill="#39ff6a" fill-opacity=".03"/>'
        '</pattern>'
        '<pattern id="pd" width="22" height="22" patternUnits="userSpaceOnUse">'
        '<circle cx="2" cy="2" r=".9" fill="#39ff6a" fill-opacity=".06"/>'
        '</pattern>'
        f'<linearGradient id="shoot" x1="0" x2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/><stop offset="1" stop-color="{ACCENT}"/></linearGradient>'
        f'<radialGradient id="halo"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".55"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
        f'<clipPath id="panel"><rect width="{W}" height="{H}" rx="14"/></clipPath>'
        '</defs>',
        f'<g clip-path="url(#panel)">'
        f'<rect width="{W}" height="{H}" fill="url(#sky)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#pd)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#scan)"/>',
    ]

    # terminal window bar
    o.append(
        f'<rect width="{W}" height="42" fill="#0d1810" fill-opacity=".88"/>'
        f'<line x1="0" y1="42" x2="{W}" y2="42" stroke="{ACCENT}" stroke-opacity=".18"/>'
        f'<circle cx="26" cy="21" r="4.5" fill="#ff5f56" opacity=".75"/>'
        f'<circle cx="42" cy="21" r="4.5" fill="#ffbd2e" opacity=".75"/>'
        f'<circle cx="58" cy="21" r="4.5" fill="{ACCENT}" opacity=".85"/>'
        f'<text x="78" y="26" {MONO} font-size="13.5" font-weight="700" fill="{ACCENT}">&gt; git log --year-in-code</text>'
        f'<text x="{W - 24}" y="26" {MONO} font-size="12.5" fill="#5b7a64" text-anchor="end">3D isometric activity · live metrics</text>'
    )

    # sky: phosphor stars and shooting beams
    for i in range(65):
        sx, sy, r = (i * 211 + 37) % W, 50 + (i * 97 + 11) % 280, .7 + (i % 3) * .4
        scol = ACCENT if i % 3 == 0 else "#a7f3d0"
        o.append(f'<circle cx="{sx}" cy="{sy}" r="{r}" fill="{scol}" opacity=".35"><animate attributeName="opacity" values=".08;.8;.08" dur="{2.5 + i % 6 * .7:.1f}s" begin="{i % 7 * .4:.1f}s" repeatCount="indefinite"/></circle>')
    for k, (y0, dur, beg) in enumerate([(95, 9, 2.5), (170, 13, 7)]):
        o.append(f'<g opacity="0"><rect x="0" y="0" width="120" height="2" rx="1" fill="url(#shoot)" transform="rotate(20)"/>'
                 f'<animateTransform attributeName="transform" type="translate" values="{200 + k * 300} {y0 - 60};{620 + k * 300} {y0 + 90}" keyTimes="0;1" dur="1.1s" begin="{beg}s;shoot{k}.end+{dur}s" id="shoot{k}" fill="freeze"/>'
                 f'<animate attributeName="opacity" values="0;1;0" dur="1.1s" begin="{beg}s;shoot{k}.end+{dur}s"/></g>')

    def P(c, r, h=0.0):
        return (ox + c * wx + r * dx, oy + c * wy + r * dy - h)

    def pts(ps):
        return " ".join(f"{round(a)},{round(b)}" for a, b in ps)

    # the city: phosphor green -> emerald -> terminal teal hologram skyline
    LOOP, RIPPLE_START = 5.0, 4.2
    peak_xy = None
    for c, r, cnt, date in cells:
        h = 2.0 if cnt == 0 else 7 + (HMAX - 7) * (cnt / mx) ** .6
        lift = 8 if cnt == 0 else 26
        hue = 132 + (c / max(n - 1, 1)) * 42  # phosphor green -> emerald -> CRT teal
        sat = 26 if cnt == 0 else 78
        lt = 12 if cnt == 0 else 36 + 7 * level(cnt)

        def faces(hh):
            A, B, C, D = P(c, r, hh), P(c + 1, r, hh), P(c + 1, r + 1, hh), P(c, r + 1, hh)
            b, cc_, dd = P(c + 1, r), P(c + 1, r + 1), P(c, r + 1)
            return [pts([A, B, C, D]), pts([B, C, cc_, b]), pts([D, C, cc_, dd])]

        flat, full, up = faces(0), faces(h), faces(h + lift)
        begin = .5 + c * .04
        p = .03 + c / max(n - 1, 1) * .8
        kt = f"0;{p:.3f};{p + .06:.3f};{p + .13:.3f};1"
        g = []
        for i, (shift, f0, f1, f2) in enumerate(zip((0, -11, -19), flat, full, up)):
            col = f"hsl({hue:.0f},{sat}%,{max(lt + shift, 5)}%)"
            flash = (f'<animate attributeName="fill" values="{col};{col};hsl({hue:.0f},100%,{min(lt + 36, 90)}%);{col};{col}" keyTimes="{kt}" dur="{LOOP}s" begin="{RIPPLE_START}s" repeatCount="indefinite"/>' if i == 0 else "")
            g.append(f'<polygon points="{f0}" fill="{col}">'
                     f'<animate attributeName="points" from="{f0}" to="{f1}" begin="{begin:.2f}s" dur=".7s" fill="freeze"/>'
                     f'<animate attributeName="points" values="{f1};{f1};{f2};{f1};{f1}" keyTimes="{kt}" dur="{LOOP}s" begin="{RIPPLE_START}s" repeatCount="indefinite"/>{flash}</polygon>')
        o.append("".join(g))
        if date == d["peak"]["date"]:
            peak_xy = (P(c + .5, r + .5, h), begin)

    # best day marker
    if peak_xy and d["peak"]["contributionCount"]:
        (px, py), b = peak_xy
        day = dt.date.fromisoformat(d["peak"]["date"]).strftime("%d %b %Y").lstrip("0")
        left = px > 600
        lx = px - 196 if left else px + 30
        ly = py - 62
        inner = (f'<circle cx="{px:.1f}" cy="{py:.1f}" r="26" fill="url(#halo)"><animate attributeName="r" values="18;34;18" dur="2s" repeatCount="indefinite"/></circle>'
                 f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{ACCENT}"/>'
                 f'<path d="M{px:.1f} {py:.1f} L{lx + (166 if left else 0):.1f} {ly + 24:.1f}" stroke="{ACCENT}" stroke-width="1.5" stroke-dasharray="3 3"/>'
                 f'<rect x="{lx:.1f}" y="{ly:.1f}" width="166" height="48" rx="8" fill="#071009" stroke="{ACCENT}" stroke-opacity=".65"/>'
                 f'<text x="{lx + 12:.1f}" y="{ly + 20:.1f}" {MONO} font-size="11.5" fill="{ACCENT}">peak · {day}</text>'
                 f'<text x="{lx + 12:.1f}" y="{ly + 39:.1f}" {MONO} font-size="14" font-weight="700" fill="#e8fff0">{d["peak"]["contributionCount"]} commits</text>')
        o.append(appear(inner, b + 1.4, 8))

    # headline
    o.append(countup(44, 112, d["total"], .4, 46, "#e8fff0"))
    o.append(appear(f'<text x="44" y="140" {MONO} font-size="15.5" fill="#7fa88b">contributions in the last 12 months · {d["active"]} active days</text>', 1.2, 6))

    # stat tiles
    tiles = [("commits", d["commits"], "12 months"), ("pull requests", d["prs"], "12 months"),
             ("stars earned", d["stars"], "all repos"), ("forks", d["forks"], "all repos"),
             ("public repos", d["repos"], "owned"), ("best streak", d["streak"], "days in a row")]
    x0, y0, tw, th, gap = 870, 86, 142, 84, 12
    for i, (label, val, sub) in enumerate(tiles):
        x, y = x0 + (i % 2) * (tw + gap), y0 + (i // 2) * (th + gap)
        b = 1.0 + i * .15
        inner = (f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="10" fill="{ACCENT}" fill-opacity=".05" stroke="{ACCENT}" stroke-opacity=".2"/>'
                 f'<text x="{x + 14}" y="{y + 24}" {MONO} font-size="12" fill="#82a88d">&gt; {label}</text>'
                 f'<text x="{x + 14}" y="{y + 74}" {MONO} font-size="10.5" fill="#4f6d58">{sub}</text>')
        o.append(appear(inner, b))
        o.append(countup(x + 14, y + 57, val, b + .3, 27, ACCENT if i < 2 else "#e8fff0"))

    # languages: donut that draws itself, then turns slowly
    total = sum(v[0] for _, v in d["langs"]) or 1
    top = d["langs"][:5]
    rest = total - sum(v[0] for _, v in top)
    parts = [(nm, v[0], v[1]) for nm, v in top] + ([("Other", rest, "#4b6453")] if rest > 0 else [])
    cx, cy, R = 930, 560, 56
    circ = 2 * math.pi * R
    o.append(appear(f'<text x="{x0}" y="{cy - 88}" {MONO} font-size="14.5" font-weight="700" fill="#e8fff0">&gt; top_languages</text>'
                    f'<text x="{x0 + 296}" y="{cy - 88}" {MONO} font-size="10.5" fill="#4f6d58" text-anchor="end">by code size</text>', 2.0, 6))
    seg, acc = [], 0.0
    for i, (nm, size, color) in enumerate(parts):
        ln = size / total * circ
        b = 2.2 + i * .18
        seg.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{color}" stroke-width="18" stroke-dasharray="0 {circ:.1f}" stroke-dashoffset="{-acc:.1f}">'
                   f'<animate attributeName="stroke-dasharray" from="0 {circ:.1f}" to="{max(ln - 2, .5):.1f} {circ:.1f}" begin="{b:.2f}s" dur=".6s" fill="freeze"/></circle>')
        acc += ln
        ly = cy - 62 + i * 24
        o.append(appear(f'<circle cx="{x0 + 132}" cy="{ly - 4}" r="5" fill="{color}"/>'
                        f'<text x="{x0 + 144}" y="{ly}" {MONO} font-size="13" fill="#d9f5e2">{nm}</text>'
                        f'<text x="{x0 + 296}" y="{ly}" {MONO} font-size="12" fill="#7fa88b" text-anchor="end">{size / total * 100:.1f}%</text>', b, 4))
    o.append(f'<g transform="rotate(-90 {cx} {cy})"><g>{"".join(seg)}'
             f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="40s" begin="3.5s" repeatCount="indefinite"/></g></g>')
    o.append(f'<text x="{cx}" y="{cy + 6}" {MONO} font-size="17" font-weight="700" fill="{ACCENT}" text-anchor="middle">{len(d["langs"])}</text>'
             f'<text x="{cx}" y="{cy + 22}" {MONO} font-size="10" fill="#7fa88b" text-anchor="middle">langs</text>')

    o.append(f'<text x="44" y="{H - 24}" {MONO} font-size="11.5" fill="#4f6d58">// one building per day · taller = more contributions · updated {dt.date.today():%d %b %Y}</text>')
    o.append(f'</g><rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="14" fill="none" stroke="{ACCENT}" stroke-opacity=".24" stroke-width="1.5"/></svg>')
    return "".join(o)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--accent" in args:
        i = args.index("--accent")
        ACCENT = args[i + 1]
        del args[i:i + 2]
    login, out = args[0], args[1]
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w") as f:
        f.write(render(fetch(login, token)))
    print(f"wrote {out}")
