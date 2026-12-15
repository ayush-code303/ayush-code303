"""Draws profile/snake.svg: a glowing contribution snake built from the last 12 months
of the GitHub contribution graph, styled to match the dark indigo + accent profile UI.
The snake navigates along the grid in clean orthogonal moves, eating every active
contribution cell before the board regenerates in a wave.
Real data from the GitHub GraphQL API. Standard library only.

Usage: GITHUB_TOKEN=... python3 scripts/snake.py <github-user> <output.svg> [--accent "#d7ff3c"]
"""
import math
import os
import sys
from collections import deque

from city import fetch, level

P, S = 15, 12            # cell pitch, cell size
GX, GY = 34, 72          # grid origin inside the panel
SPEED = 155.0            # px per second: crisp arcade snake pace
SEGMENTS = 6             # head + 5 trailing body segments
SEG_GAP = 13.0           # px spacing between segments along path
ACCENT = "#39ff6a"       # set with --accent


def palette(accent):
    """Empty-day tile + four contribution levels, mixed from the accent into the terminal base."""
    a = [int(accent[i:i + 2], 16) for i in (1, 3, 5)]
    base = (8, 16, 10)
    return ["#39ff6a"] + [
        "#" + "".join(f"{round(b + (x - b) * t):02x}" for x, b in zip(a, base))
        for t in (.24, .48, .74)
    ] + [accent]


CELLS = palette(ACCENT)
MONO = 'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"'


def center(c, r):
    return GX + c * P + S / 2, GY + r * P + S / 2


def route_active(active_cells, cols):
    """Visit every active contribution cell using shortest orthogonal grid hops."""
    if not active_cells:
        return []
    left = set(active_cells)
    cur = min(left, key=lambda cell: (cell[0], abs(cell[1] - 3)))
    order = [cur]
    left.discard(cur)

    while left:
        seen = {cur: None}
        q = deque([cur])
        found = None
        while q:
            node = q.popleft()
            if node in left:
                found = node
                break
            c, r = node
            for nb in ((c + 1, r), (c, r + 1), (c, r - 1), (c - 1, r)):
                nc, nr = nb
                if 0 <= nc < cols and 0 <= nr < 7 and nb not in seen:
                    seen[nb] = node
                    q.append(nb)
        if found is None:
            break
        hop, node = [], found
        while node != cur:
            hop.append(node)
            node = seen[node]
        hop.reverse()
        for h in hop:
            order.append(h)
            left.discard(h)
        cur = found

    return order


def build_path(points, rc=4.5):
    """Build an SVG path with subtly rounded 90-degree corners, returning (d, total_len, dist_at_point)."""
    if len(points) < 2:
        p = points[0]
        return f"M{p[0]:.1f} {p[1]:.1f}", 1.0, [0.0]

    d = [f"M{points[0][0]:.1f} {points[0][1]:.1f}"]
    at = [0.0]
    pos = points[0]
    dist = 0.0

    for i in range(1, len(points)):
        v = points[i]
        if i == len(points) - 1:
            dist += math.dist(pos, v)
            d.append(f"L{v[0]:.1f} {v[1]:.1f}")
            at.append(dist)
            break
        a, b = points[i - 1], points[i + 1]
        vx1, vy1 = v[0] - a[0], v[1] - a[1]
        vx2, vy2 = b[0] - v[0], b[1] - v[1]
        lin = math.hypot(vx1, vy1)
        lout = math.hypot(vx2, vy2)
        if lin == 0 or lout == 0:
            at.append(dist)
            continue
        dot = (vx1 * vx2 + vy1 * vy2) / (lin * lout)
        if dot > 0.999:
            dist += math.dist(pos, v)
            d.append(f"L{v[0]:.1f} {v[1]:.1f}")
            at.append(dist)
            pos = v
            continue
        r = min(rc, lin / 2.2, lout / 2.2)
        p1 = (v[0] - vx1 / lin * r, v[1] - vy1 / lin * r)
        p2 = (v[0] + vx2 / lout * r, v[1] + vy2 / lout * r)
        dist += math.dist(pos, p1)
        d.append(f"L{p1[0]:.1f} {p1[1]:.1f}")
        qlen = 0.5 * (math.dist(p1, v) + math.dist(v, p2) + math.dist(p1, p2))
        at.append(dist + qlen / 2.0)
        dist += qlen
        d.append(f"Q{v[0]:.1f} {v[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
        pos = p2

    return " ".join(d), max(dist, 1.0), at


def render(weeks, total, streak=0):
    n = len(weeks)
    W = GX * 2 + n * P - (P - S)
    H = GY + 7 * P - (P - S) + 48

    days = {}
    for c, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            days[(c, d["weekday"])] = d["contributionCount"]

    active_cells = {k for k, v in days.items() if v > 0}
    active = len(active_cells)

    order = route_active(active_cells, n)
    if order:
        first_y = center(*order[0])[1]
        last_y = center(*order[-1])[1]
        entry = (-70.0, first_y)
        exit_pt = (W + 70.0, last_y)
        pts = [entry] + [center(*cell) for cell in order] + [exit_pt]
    else:
        mid_y = GY + 3 * P + S / 2
        pts = [(-70.0, mid_y), (W + 70.0, mid_y)]

    path, L, at = build_path(pts)
    move = L / SPEED
    tail_lag = (SEGMENTS - 1) * SEG_GAP / SPEED
    T = move + tail_lag + 2.4

    eaten = {}
    for i, cell in enumerate(order):
        if cell in active_cells and cell not in eaten:
            eaten[cell] = at[i + 1] / SPEED / T

    respawn_base = (move + tail_lag + 0.35) / T

    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="Contribution snake: a glowing terminal snake sweeps through the last 12 months of active GitHub contributions.">',
        '<defs>'
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#0c150e"/>'
        '<stop offset=".55" stop-color="#070c08"/>'
        '<stop offset="1" stop-color="#030504"/>'
        '</linearGradient>'
        '<pattern id="pd" width="20" height="20" patternUnits="userSpaceOnUse">'
        '<circle cx="2" cy="2" r="1" fill="#39ff6a" fill-opacity=".07"/>'
        '</pattern>'
        '<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">'
        '<rect width="4" height="1" fill="#39ff6a" fill-opacity=".035"/>'
        '</pattern>'
        '<filter id="blur" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur stdDeviation="52"/>'
        '</filter>'
        '<filter id="glow" x="-60%" y="-60%" width="220%" height="220%">'
        '<feGaussianBlur stdDeviation="2.6" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
        '</filter>'
        f'<linearGradient id="scanbar" x1="0" x2="1">'
        f'<stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{ACCENT}" stop-opacity=".9"/>'
        f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/>'
        f'</linearGradient>'
        f'<clipPath id="panel"><rect width="{W}" height="{H}" rx="14"/></clipPath>'
        '</defs>',
        f'<g clip-path="url(#panel)">'
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>'
        f'<circle cx="150" cy="40" r="120" fill="{ACCENT}" opacity=".12" filter="url(#blur)"/>'
        f'<circle cx="{W - 140}" cy="{H}" r="130" fill="#2dd4bf" opacity=".12" filter="url(#blur)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#pd)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#scan)"/>'
        f'<rect width="{W}" height="40" fill="#0d1810" fill-opacity=".88"/>'
        f'<line x1="0" y1="40" x2="{W}" y2="40" stroke="{ACCENT}" stroke-opacity=".18"/>'
        f'<circle cx="24" cy="20" r="4.2" fill="#ff5f56" opacity=".75"/>'
        f'<circle cx="39" cy="20" r="4.2" fill="#ffbd2e" opacity=".75"/>'
        f'<circle cx="54" cy="20" r="4.2" fill="{ACCENT}" opacity=".85"/>'
        f'<rect y="39" width="220" height="2" fill="url(#scanbar)">'
        f'<animate attributeName="x" values="-220;{W}" dur="5.2s" repeatCount="indefinite"/>'
        f'</rect>',
    ]

    # Contribution grid tiles
    for (c, r), cnt in days.items():
        x, y = GX + c * P, GY + r * P
        o.append(f'<rect x="{x}" y="{y}" width="{S}" height="{S}" rx="2.5" fill="{ACCENT}" fill-opacity=".07"/>')
        if cnt and (c, r) in eaten:
            col = CELLS[level(cnt)]
            k = eaten[(c, r)]
            k_eat = min(k + 0.003, 0.96)
            g = min(respawn_base + (c / max(n, 1)) * 0.055, 0.985)
            g_end = min(g + 0.012, 0.996)
            o.append(
                f'<rect x="{x}" y="{y}" width="{S}" height="{S}" rx="2.5" fill="{col}">'
                f'<animate attributeName="opacity" values="1;1;0;0;1;1" '
                f'keyTimes="0;{k:.5f};{k_eat:.5f};{g:.5f};{g_end:.5f};1" '
                f'dur="{T:.2f}s" repeatCount="indefinite"/>'
                f'</rect>'
            )

    # Snake segments: glowing white-mint CRT head + phosphor-to-teal trailing body
    seg_colors = ["#e8fff0", "#6bff95", "#39ff6a", "#22c55e", "#2dd4bf", "#14b8a6"]
    for j in range(SEGMENTS - 1, -1, -1):
        lag = (j * SEG_GAP) / SPEED
        t0 = lag / T
        t1 = (lag + move) / T
        if j == 0:
            motion = (
                f'path="{path}" rotate="auto" keyPoints="0;1;1" '
                f'keyTimes="0;{t1:.5f};1" calcMode="linear" dur="{T:.2f}s" repeatCount="indefinite"'
            )
            o.append(
                f'<g filter="url(#glow)">'
                f'<rect x="-6.5" y="-6.2" width="13.5" height="12.4" rx="3.4" fill="{seg_colors[0]}" stroke="{ACCENT}" stroke-width="1"/>'
                f'<circle cx="3.2" cy="-2.7" r="1.45" fill="#030504"/>'
                f'<circle cx="3.2" cy="2.7" r="1.45" fill="#030504"/>'
                f'<circle cx="3.6" cy="-2.9" r=".5" fill="{ACCENT}"/>'
                f'<circle cx="3.6" cy="2.5" r=".5" fill="{ACCENT}"/>'
                f'<animateMotion {motion}/>'
                f'</g>'
            )
        else:
            sz = max(6.8, 12.2 - j * 1.05)
            rx = max(2.0, 3.2 - j * 0.2)
            op = max(0.45, 0.96 - j * 0.1)
            motion = (
                f'path="{path}" rotate="auto" keyPoints="0;0;1;1" '
                f'keyTimes="0;{t0:.5f};{t1:.5f};1" calcMode="linear" dur="{T:.2f}s" repeatCount="indefinite"'
            )
            o.append(
                f'<g>'
                f'<rect x="{-sz / 2:.1f}" y="{-sz / 2:.1f}" width="{sz:.1f}" height="{sz:.1f}" '
                f'rx="{rx:.1f}" fill="{seg_colors[min(j, len(seg_colors) - 1)]}" opacity="{op:.2f}"/>'
                f'<animateMotion {motion}/>'
                f'</g>'
            )

    # Terminal titlebar text
    o.append(f'<text x="72" y="25" {MONO} font-size="13" font-weight="700" fill="{ACCENT}">&gt; ./snake --contributions</text>')
    o.append(
        f'<text x="{W - 22}" y="25" {MONO} font-size="11.5" fill="#5b7a64" text-anchor="end">'
        f'chasing every commit · last 12 months</text>'
    )

    # Footer text + phosphor intensity legend
    streak_part = f" · {streak}d best streak" if streak else ""
    o.append(
        f'<text x="{GX}" y="{H - 17}" {MONO} font-size="11.5" fill="#7fa88b">'
        f'// {active} active days · {total:,} contributions{streak_part}</text>'
    )

    lx = W - GX - 122
    ly = H - 26
    o.append(f'<text x="{lx - 8}" y="{H - 17}" {MONO} font-size="11" fill="#4f6d58" text-anchor="end">Less</text>')
    for idx in range(5):
        fill = f'fill="{ACCENT}" fill-opacity=".09"' if idx == 0 else f'fill="{CELLS[idx]}"'
        o.append(f'<rect x="{lx + idx * 15}" y="{ly}" width="11" height="11" rx="2.2" {fill}/>')
    o.append(f'<text x="{lx + 79}" y="{H - 17}" {MONO} font-size="11" fill="#4f6d58">More</text>')

    o.append(
        f'</g><rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="14" '
        f'fill="none" stroke="{ACCENT}" stroke-opacity=".24" stroke-width="1.5"/></svg>'
    )
    return "".join(o)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--accent" in args:
        i = args.index("--accent")
        ACCENT = args[i + 1]
        CELLS[:] = palette(ACCENT)
        del args[i:i + 2]
    login, out = args[0], args[1]
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN")
    data = fetch(login, token)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w") as f:
        f.write(render(data["weeks"], data["total"], data.get("streak", 0)))
    print(f"wrote {out}")
