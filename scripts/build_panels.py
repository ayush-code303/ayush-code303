"""Build CRT Terminal-themed animated GitHub profile SVG panels from profile.json.

Usage: python3 scripts/build_panels.py profile.json .
"""
import base64
import html
import json
import math
import pathlib
import sys
import textwrap
import urllib.request

FONTS_DIR = pathlib.Path("/tmp/termfonts")


def esc(s):
    return html.escape(str(s), quote=True)


def font_b64(name):
    return base64.b64encode((FONTS_DIR / name).read_bytes()).decode()


FONTS = (
    "<style>"
    f"@font-face{{font-family:STM;font-weight:400;src:url(data:font/woff2;base64,{font_b64('share-tech-mono.woff2')}) format('woff2')}}"
    f"@font-face{{font-family:JBM;font-weight:500;src:url(data:font/woff2;base64,{font_b64('jetbrains-mono-500.woff2')}) format('woff2')}}"
    f"@font-face{{font-family:JBM;font-weight:700;src:url(data:font/woff2;base64,{font_b64('jetbrains-mono-700.woff2')}) format('woff2')}}"
    ".dig{font-family:STM,JBM,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:400}"
    ".tm{font-family:JBM,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:500}"
    ".tmb{font-family:JBM,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:700}"
    "</style>"
)

# Terminal CRT obsidian surface + scanlines + phosphor dot matrix
BG = (
    '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#0c150e"/>'
    '<stop offset=".55" stop-color="#070c08"/>'
    '<stop offset="1" stop-color="#030504"/>'
    '</linearGradient>'
)
SCANLINES = (
    '<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">'
    '<rect width="4" height="1" fill="#39ff6a" fill-opacity=".035"/>'
    '</pattern>'
)
DOTS = (
    '<pattern id="pd" width="20" height="20" patternUnits="userSpaceOnUse">'
    '<circle cx="2" cy="2" r="1" fill="#39ff6a" fill-opacity=".075"/>'
    '</pattern>'
)
BLUR = '<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="56"/></filter>'
GLOW = (
    '<filter id="pglow" x="-20%" y="-20%" width="140%" height="140%">'
    '<feGaussianBlur stdDeviation="4" result="g"/>'
    '<feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge>'
    '</filter>'
)

PHOSPHOR, EMERALD, TEAL, AMBER = "#39ff6a", "#22c55e", "#2dd4bf", "#f59e0b"


def fit(text, size, max_w, em=0.6):
    return round(min(size, max_w / max(1, len(text) * em)), 1)


def blob(cx, cy, r, color, dx, dy, dur, op=".22"):
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" opacity="{op}" filter="url(#blur)">'
        f'<animateTransform attributeName="transform" type="translate" values="0 0;{dx} {dy};0 0" '
        f'dur="{dur}s" repeatCount="indefinite" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/>'
        f'</circle>'
    )


def term_bar(W, cmd, A, right_text=""):
    dots = (
        '<circle cx="26" cy="22" r="4.5" fill="#ff5f56" opacity=".75"/>'
        '<circle cx="42" cy="22" r="4.5" fill="#ffbd2e" opacity=".75"/>'
        f'<circle cx="58" cy="22" r="4.5" fill="{A}" opacity=".85"/>'
    )
    right = (
        f'<text x="{W - 24}" y="26" class="tm" font-size="13" fill="#5b7a64" text-anchor="end">{esc(right_text)}</text>'
        if right_text
        else ""
    )
    return (
        f'<rect width="{W}" height="42" fill="#0d1810" fill-opacity=".85"/>'
        f'<line x1="0" y1="42" x2="{W}" y2="42" stroke="{A}" stroke-opacity=".16"/>'
        f'{dots}'
        f'<text x="78" y="26" class="tmb" font-size="13.5" fill="{A}">{esc(cmd)}</text>'
        f'{right}'
    )


def panel(W, H, title, body, label, A, right_text="", show_bar=True):
    bar = term_bar(W, title, A, right_text) if (show_bar and title) else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="{esc(label)}">'
        f'{FONTS}<defs>{BG}{BLUR}{GLOW}{SCANLINES}{DOTS}'
        f'<clipPath id="pc"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>'
        f'<g clip-path="url(#pc)">'
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#pd)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#scan)"/>'
        f'{body}{bar}</g>'
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="14" '
        f'fill="none" stroke="{A}" stroke-opacity=".24" stroke-width="1.5"/></svg>'
    )


def hero(p, A):
    W, H = 1200, 410
    name = p["name"].upper()
    ns = fit(name, 88, 760, 0.56)
    roles = " | ".join(p["roles"])
    rs = fit(roles, 23, 760, 0.58)
    role_svg = f' <tspan fill="{A}">|</tspan> '.join(esc(r) for r in p["roles"])

    # CRT radar reticle on the right featuring a glowing >303 nod to Ayush's avatar
    rings = ""
    for i, (r, dur, c) in enumerate([(62, 16, A), (104, 24, EMERALD), (146, 34, TEAL), (188, 46, A)]):
        dash = ' stroke-dasharray="4 8"' if i % 2 else ' stroke-dasharray="16 6"'
        rings += (
            f'<g><circle r="{r}" fill="none" stroke="{A}" stroke-opacity=".18" stroke-width="1.2"{dash}/>'
            f'<circle cx="{r}" cy="0" r="{5.5 - i * 0.7:.1f}" fill="{c}">'
            f'<animate attributeName="opacity" values="1;.35;1" dur="2.2s" repeatCount="indefinite" begin="{i * .4}s"/></circle>'
            f'<animateTransform attributeName="transform" type="rotate" from="{i * 70} 0 0" '
            f'to="{i * 70 + (360 if i % 2 == 0 else -360)} 0 0" dur="{dur}s" repeatCount="indefinite"/></g>'
        )
    crosshair = (
        f'<line x1="-196" y1="0" x2="196" y2="0" stroke="{A}" stroke-opacity=".12" stroke-width="1"/>'
        f'<line x1="0" y1="-196" x2="0" y2="196" stroke="{A}" stroke-opacity=".12" stroke-width="1"/>'
        f'<rect x="-46" y="-22" width="92" height="44" rx="8" fill="#050b07" stroke="{A}" stroke-opacity=".55" stroke-width="1.5"/>'
        f'<text y="8" text-anchor="middle" class="dig" font-size="26" fill="{A}" filter="url(#pglow)">&gt;303</text>'
    )

    chips, x = "", 54
    for k, chip in enumerate(p.get("chips", [])[:2]):
        label_txt = f"> {chip}" if k == 0 else chip
        w = round(len(label_txt) * 11.2 + (36 if k == 0 else 58))
        if k == 0:
            chips += (
                f'<rect x="{x}" y="320" width="{w}" height="42" rx="8" fill="{A}"/>'
                f'<text x="{x + w / 2}" y="346" text-anchor="middle" class="tmb" font-size="16" fill="#041007">{esc(label_txt)}</text>'
            )
        else:
            chips += (
                f'<rect x="{x}" y="320" width="{w}" height="42" rx="8" fill="#0a160e" stroke="{A}" stroke-opacity=".38"/>'
                f'<circle cx="{x + 22}" cy="341" r="5" fill="{A}">'
                f'<animate attributeName="opacity" values="1;.25;1" dur="1.4s" repeatCount="indefinite"/></circle>'
                f'<text x="{x + 38}" y="346" class="tm" font-size="15.5" fill="#c8e6d0">{esc(label_txt)}</text>'
            )
        x += w + 14

    cmd = "whoami --verbose"
    cw = len(cmd) * 13.5

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(p['name'])}. {esc(roles)}.">
{FONTS}<defs>{BG}{BLUR}{GLOW}{SCANLINES}{DOTS}
<clipPath id="card"><rect width="{W}" height="{H}" rx="16"/></clipPath>
<linearGradient id="name" x1="0" x2="1" y1="0" y2="0">
  <stop offset="0" stop-color="#e8fff0"/>
  <stop offset=".42" stop-color="#e8fff0"/>
  <stop offset=".52" stop-color="{A}"><animate attributeName="offset" values="-.2;1.2" dur="4.2s" repeatCount="indefinite"/></stop>
  <stop offset=".62" stop-color="#e8fff0"><animate attributeName="offset" values="-.1;1.3" dur="4.2s" repeatCount="indefinite"/></stop>
  <stop offset="1" stop-color="#e8fff0"/>
</linearGradient>
<clipPath id="typed"><rect x="116" y="76" height="38" width="0">
  <animate attributeName="width" values="0;0;{cw};{cw};0" keyTimes="0;.08;.32;.9;1" dur="7s" repeatCount="indefinite"/>
</rect></clipPath>
</defs>
<g clip-path="url(#card)">
  <rect width="{W}" height="{H}" fill="url(#bg)"/>
  {blob(180, 90, 170, A, 50, 30, 12, ".16")}
  {blob(980, 320, 190, TEAL, -60, -25, 14, ".16")}
  {blob(600, 410, 150, EMERALD, 40, -40, 10, ".18")}
  <rect width="{W}" height="{H}" fill="url(#pd)"/>
  <rect width="{W}" height="{H}" fill="url(#scan)"/>
  {term_bar(W, "ayush@303:~", A, "zsh · utf-8 · 80x24")}
  <g class="tmb" font-size="22">
    <text x="54" y="102" fill="{A}">&gt;_</text>
    <text x="116" y="102" fill="#d9f5e2" clip-path="url(#typed)">{cmd}</text>
    <rect x="116" y="81" width="12" height="25" fill="{A}">
      <animate attributeName="x" values="116;116;{120 + cw};{120 + cw};116" keyTimes="0;.08;.32;.9;1" dur="7s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="1;0;1" dur="0.9s" repeatCount="indefinite"/>
    </rect>
  </g>
  <text x="52" y="218" class="dig" font-size="{ns}" letter-spacing="2" fill="url(#name)" filter="url(#pglow)">{esc(name)}</text>
  <text x="54" y="274" class="tm" font-size="{rs}" fill="#9bc2a6">{role_svg}</text>
  <g>{chips}</g>
  <g transform="translate(990 226)">{rings}{crosshair}</g>
</g>
<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="16" fill="none" stroke="{A}" stroke-opacity=".28" stroke-width="1.5"/>
</svg>"""


def about(p, A):
    W = 1200
    heads = p["headlines"]
    lines = textwrap.wrap(p["about"], 84)
    H = 226 + len(lines) * 28 + (46 if p.get("now") else 0)
    step = 3.8
    T = step * len(heads)
    rot = ""
    for i, h in enumerate(heads):
        a, b = i / len(heads), (i + 1) / len(heads)
        f = 0.08 / len(heads)
        s = fit(h, 30, 1120, 0.56)
        kt = f"0;{a:.4f};{a + f:.4f};{b - f:.4f};{b:.4f};1"
        rot += (
            f'<text x="34" y="108" class="dig" font-size="{s}" letter-spacing=".5" fill="{A}" opacity="0">'
            f'&gt; {esc(h)}'
            f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt}" dur="{T}s" repeatCount="indefinite"/>'
            f'<animateTransform attributeName="transform" type="translate" values="0 14;0 14;0 0;0 0;0 -12;0 -12" '
            f'keyTimes="{kt}" dur="{T}s" repeatCount="indefinite"/></text>'
        )
    bar = (
        f'<rect x="34" y="128" width="64" height="3" rx="1.5" fill="{A}">'
        f'<animate attributeName="width" values="64;210;64" dur="{step}s" repeatCount="indefinite"/></rect>'
    )
    text = "".join(
        f'<text x="34" y="{174 + i * 28}" class="tm" font-size="16.5" fill="#b7d4bf">{esc(t)}</text>'
        for i, t in enumerate(lines)
    )
    now = ""
    if p.get("now"):
        now = (
            f'<rect x="34" y="{H - 48}" width="10" height="16" rx="1.5" fill="{A}">'
            f'<animate attributeName="opacity" values="1;0.15;1" dur="1.1s" repeatCount="indefinite"/></rect>'
            f'<text x="54" y="{H - 35}" class="tm" font-size="15.5" fill="#e6faec">'
            f'<tspan class="tmb" fill="{A}">status --now:</tspan> {esc(p["now"])}</text>'
        )
    body = (
        blob(1060, 60, 160, EMERALD, -35, 25, 12, ".16")
        + blob(1140, H, 140, TEAL, -25, -20, 10, ".14")
        + rot
        + bar
        + text
        + now
    )
    label = " ".join(heads) + " " + p["about"] + (f" Right now: {p['now']}" if p.get("now") else "")
    return panel(W, H, "> cat ~/about.md", body, label, A, right_text="READ-ONLY"), label


def icon(kind, c):
    if kind == "linkedin":
        return f'<rect x="-13" y="-13" width="26" height="26" rx="5" fill="{c}"/><text y="6" text-anchor="middle" class="tmb" font-size="16" fill="#041007">in</text>'
    if kind == "discord":
        return (
            f'<path d="M-11 -9 q11 -3 22 0 c3 6 4 13 2 18 q-5 3 -9 3 l-2 -3 q4 -1 6 -2 '
            f'M-11 -9 c-3 6 -4 13 -2 18 q5 3 9 3 l2 -3 q-4 -1 -6 -2" '
            f'fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="-5" cy="1" r="2.2" fill="{c}"/><circle cx="5" cy="1" r="2.2" fill="{c}"/>'
        )
    if kind == "email":
        return (
            f'<rect x="-14" y="-10" width="28" height="20" rx="4" fill="none" stroke="{c}" stroke-width="2.3"/>'
            f'<path d="M-13 -8 L0 2 L13 -8" fill="none" stroke="{c}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    return f'<text y="7" text-anchor="middle" class="dig" font-size="20" fill="{c}">&gt;_</text>'


LINK_COLORS = {
    "linkedin": "#38bdf8",
    "github": PHOSPHOR,
    "discord": "#34d399",
    "email": TEAL,
    "x": "#d9f5e2",
    "website": PHOSPHOR,
}


def link_button(link, A):
    W, H = 390, 84
    c = LINK_COLORS.get(link["kind"], A)
    handle = link["handle"]
    body = (
        f'<circle cx="50" cy="{H / 2}" r="25" fill="{c}" fill-opacity=".12" stroke="{c}" stroke-opacity=".28" stroke-width="1">'
        f'<animate attributeName="r" values="23;27;23" dur="2.6s" repeatCount="indefinite"/></circle>'
        f'<g transform="translate(50 {H / 2})">{icon(link["kind"], c)}</g>'
        f'<text x="90" y="34" class="tm" font-size="13" fill="#6f967a">&gt; {esc(link["label"].lower())}</text>'
        f'<text x="90" y="59" class="dig" font-size="{fit(handle, 21, 240, .58)}" fill="#e8fff0">{esc(handle)}</text>'
        f'<text x="{W - 24}" y="{H / 2 + 6}" class="tmb" font-size="18" fill="{c}" text-anchor="end">-&gt;</text>'
    )
    return panel(W, H, "", body, f'{link["label"]} {handle}', A, show_bar=False)


def header(title, sub, A):
    W, H = 1200, 62
    body = (
        f'<text x="30" y="38" class="tmb" font-size="16" fill="{A}">{esc(title)}</text>'
        f'<text x="{W - 30}" y="38" class="tm" font-size="14" fill="#6f967a" text-anchor="end">{esc(sub)}</text>'
        f'<rect y="{H - 3}" width="260" height="3" fill="{A}" opacity=".8">'
        f'<animate attributeName="x" values="-260;{W}" dur="4.8s" repeatCount="indefinite"/></rect>'
    )
    return panel(W, H, "", body, f"{title}: {sub}", A, show_bar=False)


def card(pr, acc):
    W, H = 580, 194
    name = pr["repo"]
    lines = textwrap.wrap(pr.get("description", ""), 48)
    if len(lines) > 2:
        lines = [lines[0], textwrap.shorten(" ".join(lines[1:]), 48, placeholder="...")]
    lang, lc = pr.get("language", ""), pr.get("language_color", "#39ff6a")
    desc = "".join(
        f'<text x="28" y="{104 + i * 24}" class="tm" font-size="14.5" fill="#9bc2a6">{esc(t)}</text>'
        for i, t in enumerate(lines)
    )
    lang_svg = (
        f'<circle cx="35" cy="166" r="5.5" fill="{lc}"/>'
        f'<text x="49" y="171" class="tm" font-size="14" fill="#d9f5e2">{esc(lang)}</text>'
        if lang
        else ""
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="{esc(name)}: {esc(pr.get("description", ""))}">'
        f'{FONTS}<defs>{BG}{SCANLINES}{DOTS}'
        f'<clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath>'
        f'<linearGradient id="g" x1="0" x2="1">'
        f'<stop offset="0" stop-color="{acc}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{acc}" stop-opacity=".95"/>'
        f'<stop offset="1" stop-color="{acc}" stop-opacity="0"/>'
        f'</linearGradient></defs>'
        f'<g clip-path="url(#c)">'
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#pd)"/>'
        f'<rect width="{W}" height="{H}" fill="url(#scan)"/>'
        f'<circle cx="{W - 36}" cy="-8" r="115" fill="{acc}" opacity=".11"/>'
        f'<rect y="0" width="220" height="2.5" fill="url(#g)">'
        f'<animate attributeName="x" values="-220;{W}" dur="3.4s" repeatCount="indefinite"/></rect>'
        f'<text x="28" y="34" class="tm" font-size="12" fill="#5b7a64">repo://ayush-code303</text>'
        f'<text x="28" y="68" class="dig" font-size="{fit(name, 28, 520, .58)}" letter-spacing=".4" fill="#e8fff0">&gt; {esc(name)}</text>'
        f'{desc}{lang_svg}'
        f'<text x="{W - 28}" y="171" text-anchor="end" class="tmb" font-size="14" fill="{acc}">$ open -&gt;</text>'
        f'</g>'
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="14" '
        f'fill="none" stroke="{acc}" stroke-opacity=".26" stroke-width="1.5"/></svg>'
    )


def tools(ids, A):
    W = 1200
    n = len(ids)
    per = min(n, 12)
    rows = math.ceil(n / per)
    req = urllib.request.Request(
        f"https://skillicons.dev/icons?i={','.join(ids)}&perline={per}&theme=dark",
        headers={"User-Agent": "github-profile-alive"},
    )
    icons = base64.b64encode(urllib.request.urlopen(req, timeout=30).read()).decode()
    iw = per * 75
    H = 114 + rows * (iw / per) + 12
    body = (
        f'<image x="{(W - iw) / 2}" y="76" width="{iw}" height="{rows * iw / per}" '
        f'href="data:image/svg+xml;base64,{icons}"/>'
    )
    return panel(W, H, "> neofetch --stack", body, "Tools I use: " + ", ".join(ids), A, right_text="what I build with")


def main():
    cfg_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("profile.json")
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path(".")
    p = json.loads(cfg_path.read_text())
    A = p.get("accent", PHOSPHOR)

    (out / "assets").mkdir(parents=True, exist_ok=True)
    (out / "assets/hero.svg").write_text(hero(p, A))

    about_svg, _ = about(p, A)
    (out / "assets/about.svg").write_text(about_svg)

    links = p.get("links", [])[:4]
    for i, l in enumerate(links):
        (out / f"assets/link-{i + 1}.svg").write_text(link_button(l, A))

    projects = p.get("projects", [])[:4]
    accents = [PHOSPHOR, TEAL, EMERALD, AMBER]
    for i, pr in enumerate(projects):
        (out / f"assets/project-{i + 1}.svg").write_text(card(pr, accents[i % 4]))

    if projects:
        (out / "assets/header-work.svg").write_text(
            header("> ls -la ~/featured-work", p.get("work_subtitle", "projects I built"), A)
        )

    if p.get("tools"):
        (out / "assets/tools.svg").write_text(tools(p["tools"], A))

    print(f"Built {len(list((out / 'assets').glob('*.svg')))} terminal SVG panels into {out / 'assets'}")


if __name__ == "__main__":
    main()
