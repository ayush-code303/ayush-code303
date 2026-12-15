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
GX, GY = 34, 64          # grid origin inside the panel
SPEED = 155.0            # px per second: crisp arcade snake pace
SEGMENTS = 6             # head + 5 trailing body segments
SEG_GAP = 13.0           # px spacing between segments along path
ACCENT = "#d7ff3c"       # set with --accent


def palette(accent):
    """Empty-day tile + four contribution levels, mixed from the accent into the panel base."""
    a = [int(accent[i:i + 2], 16) for i in (1, 3, 5)]
    base = (11, 16, 48)
    return ["#ffffff"] + [
        "#" + "".join(f"{round(b + (x - b) * t):02x}" for x, b in zip(a, base))
        for t in (.25, .48, .72)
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
    # Start at the leftmost active cell closest to the middle row
    cur = min(left, key=lambda cell: (cell[0], abs(cell[1] - 3)))
    order = [cur]
    left.discard(cur)

    while left:
        # BFS over the full grid to reach the nearest remaining active cell orthogonally
        seen = {cur: None}
        q = deque([cur])
        found = None
        while q:
            node = q.popleft()
            if node in left:
                found = node
                break
            c, r = node
            # Prefer continuing horizontally/vertically inside the grid bounds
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

    # Collapse collinear intermediate points while tracking which original indices map to what distance
    # Actually keeping each grid cell vertex makes corner rounding & exact arrival timestamps super clean.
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
        # Straight continuation (collinear and same direction) -> no curve needed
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
        # Approximate quadratic curve length
        qlen = 0.5 * (math.dist(p1, v) + math.dist(v, p2) + math.dist(p1, p2))
        at.append(dist + qlen / 2.0)
        dist += qlen
        d.append(f"Q{v[0]:.1f} {v[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
        pos = p2

    return " ".join(d), max(dist, 1.0), at


def render(weeks, total, streak=0):
    n = len(weeks)
    W = GX * 2 + n * P - (P - S)
    H = GY + 7 * P - (P - S) + 52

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

    # First arrival time of the snake head at each active cell
    eaten = {}
    for i, cell in enumerate(order):
        if cell in active_cells and cell not in eaten:
            eaten[cell] = at[i + 1] / SPEED / T

    respawn_base = (move + tail_lag + 0.35) / T

    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="Contribution snake: a glowing snake sweeps through the last 12 months of active GitHub contributions.">',
        '<defs>'
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#161c4e"/>'
        '<stop offset=".55" stop-color="#0b1030"/>'
        '<stop offset="1" stop-color="#060a16"/>'
        '</linearGradient>'
        '<pattern id="pd" width="22" height="22" patternUnits="userSpaceOnUse">'
        '<circle cx="2" cy="2" r="1" fill="#ffffff" fill-opacity=".06"/>'
        '</pattern>'
        '<filter id="blur" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur stdDeviation="52"/>'
        '</filter>'
        '<filter id="glow" x="-60%" y="-60%" width="220%" height="220%">'
        '<feGaussianBlur stdDeviation="2.4" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
        '</filter>'
        f'<linearGradient id="scan" x1="0" x2="1">'
        f'<stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{ACCENT}" stop-opacity=".85"/>'
        f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/>'
        f'</linearGradient>'
        f'<clipPath id="panel"><rect width="{W}" height="{H}" rx="18"/></clipPath>'
        '</defs>',
        f'<g clip-path="url(#panel)">'
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>'
        f'<circle cx="150" cy="30" r="120" fill="#8b6cff" opacity=".24" filter="url(#blur)"/>'
        f'<circle cx="{W - 140}" cy="{H}" r="130" fill="#3de0ff" opacity=".18" filter="url(#blur)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#pd)"/>'
        f'<rect y="0" width="220" height="2.5" fill="url(#scan)">'
        f'<animate attributeName="x" values="-220;{W}" dur="5.5s" repeatCount="indefinite"/>'
        f'</rect>',
    ]

    # Contribution grid tiles
    for (c, r), cnt in days.items():
        x, y = GX + c * P, GY + r * P
        # Base empty tile underneath every cell
        o.append(f'<rect x="{x}" y="{y}" width="{S}" height="{S}" rx="2.8" fill="#ffffff" fill-opacity=".06"/>')
        if cnt and (c, r) in eaten:
            col = CELLS[level(cnt)]
            k = eaten[(c, r)]
            k_eat = min(k + 0.003, 0.96)
            g = min(respawn_base + (c / max(n, 1)) * 0.055, 0.985)
            g_end = min(g + 0.012, 0.996)
            o.append(
                f'<rect x="{x}" y="{y}" width="{S}" height="{S}" rx="2.8" fill="{col}">'
                f'<animate attributeName="opacity" values="1;1;0;0;1;1" '
                f'keyTimes="0;{k:.5f};{k_eat:.5f};{g:.5f};{g_end:.5f};1" '
                f'dur="{T:.2f}s" repeatCount="indefinite"/>'
                f'</rect>'
            )

    # Snake segments: drawn tail-to-head so the head renders on top
    seg_colors = ["#3de0ff", "#49d2ff", "#5ab8ff", "#6f9bff", "#847eff", "#8b6cff"]
    for j in range(SEGMENTS - 1, -1, -1):
        lag = (j * SEG_GAP) / SPEED
        t0 = lag / T
        t1 = (lag + move) / T
        if j == 0:
            motion = (
                f'path="{path}" rotate="auto" keyPoints="0;1;1" '
                f'keyTimes="0;{t1:.5f};1" calcMode="linear" dur="{T:.2f}s" repeatCount="indefinite"'
            )
            # Glowing head with subtle bright eyes
            o.append(
                f'<g filter="url(#glow)">'
                f'<rect x="-6.5" y="-6.2" width="13.5" height="12.4" rx="4.2" fill="{seg_colors[0]}"/>'
                f'<circle cx="3.2" cy="-2.7" r="1.5" fill="#060a16"/>'
                f'<circle cx="3.2" cy="2.7" r="1.5" fill="#060a16"/>'
                f'<circle cx="3.6" cy="-2.9" r=".55" fill="#ffffff"/>'
                f'<circle cx="3.6" cy="2.5" r=".55" fill="#ffffff"/>'
                f'<animateMotion {motion}/>'
                f'</g>'
            )
        else:
            sz = max(6.8, 12.2 - j * 1.05)
            rx = max(2.4, 3.8 - j * 0.25)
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

    # Header text
    o.append(f'<text x="{GX}" y="38" {MONO} font-size="14" font-weight="600" fill="{ACCENT}">~/contribution-snake</text>')
    o.append(
        f'<text x="{W - GX}" y="38" {MONO} font-size="12" fill="#8f9bc4" text-anchor="end">'
        f'chasing every commit · last 12 months</text>'
    )

    # Footer text + intensity legend
    streak_part = f" · {streak}d best streak" if streak else ""
    o.append(
        f'<text x="{GX}" y="{H - 18}" {MONO} font-size="12" fill="#8f9bc4">'
        f'{active} active days · {total:,} contributions{streak_part}</text>'
    )

    lx = W - GX - 122
    ly = H - 27
    o.append(f'<text x="{lx - 8}" y="{H - 18}" {MONO} font-size="11" fill="#5d6890" text-anchor="end">Less</text>')
    for idx in range(5):
        fill = 'fill="#ffffff" fill-opacity=".08"' if idx == 0 else f'fill="{CELLS[idx]}"'
        o.append(f'<rect x="{lx + idx * 15}" y="{ly}" width="11" height="11" rx="2.4" {fill}/>')
    o.append(f'<text x="{lx + 79}" y="{H - 18}" {MONO} font-size="11" fill="#5d6890">More</text>')

    o.append(
        f'</g><rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="18" '
        f'fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="1.5"/></svg>'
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
