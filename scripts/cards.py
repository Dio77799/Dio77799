"""Builds the SVG cards of the profile README from real GitHub numbers.

python scripts/cards.py            reads GitHub (GITHUB_TOKEN or gh auth token) and rewrites assets/
python scripts/cards.py --offline  rewrites assets/ from data/stats.json without calling GitHub

Standard library only. The workflow in .github/workflows/cards.yml runs it every day.
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from datetime import date
from xml.sax.saxutils import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASSETS = os.path.join(ROOT, "assets")
DATA = os.path.join(ROOT, "data")
USER = "Dio77799"

# Repos that are mine, my student communities, or team and client work. They are not "upstream" open source.
NOT_UPSTREAM = ["Dio77799", "informatica-administrativa-unah", "CEUTEC-Ingenieria-en-Informatica",
                "DaniRam17", "DouglasOtec", "otecglobal", "tbholvnn"]

# Night sky and sunset, the same colors as the header.
BG, BG2, LINE = "#0d1117", "#150a33", "#30254a"
TEXT, MUTED = "#eef1f6", "#9aa3b5"
PINK, ORANGE, TEAL, SUN = "#ff3f8e", "#ff8a5b", "#3ee6d4", "#ffe27a"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"


# ---------- data ----------

def token():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if t:
        return t
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("set GITHUB_TOKEN, log in with gh, or use --offline")


def graphql(query, tok):
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": query}).encode(),
                                 headers={"Authorization": f"Bearer {tok}", "User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        sys.exit(f"GitHub said: {body['errors'][0].get('message')}")
    return body["data"]


def fetch():
    tok = token()
    outside = " ".join(f"-user:{o}" for o in NOT_UPSTREAM)
    merged_q = f"author:{USER} is:pr is:merged {outside}"
    open_q = f"author:{USER} is:pr is:open {outside}"
    d = graphql(f"""{{
      user(login: "{USER}") {{
        contributionsCollection {{ contributionCalendar {{ totalContributions }} totalPullRequestContributions }}
        pullRequests {{ totalCount }}
      }}
      merged: search(query: "{merged_q}", type: ISSUE, first: 100) {{
        issueCount
        nodes {{ ... on PullRequest {{ number url mergedAt repository {{ nameWithOwner stargazerCount
          owner {{ login avatarUrl }} }} }} }}
      }}
      open: search(query: "{open_q}", type: ISSUE, first: 1) {{ issueCount }}
    }}""", tok)
    prs = [n for n in d["merged"]["nodes"] if n]
    projects = {}
    for pr in prs:
        repo = pr["repository"]
        p = projects.setdefault(repo["nameWithOwner"], {"repo": repo["nameWithOwner"], "owner": repo["owner"]["login"],
                                                        "stars": repo["stargazerCount"], "merged": 0, "last": ""})
        p["merged"] += 1
        p["last"] = max(p["last"], pr["mergedAt"] or "")
    return {
        "updated": date.today().isoformat(),
        "contributions_year": d["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "prs_opened": d["user"]["pullRequests"]["totalCount"],
        "merged_upstream": d["merged"]["issueCount"],
        "open_upstream": d["open"]["issueCount"],
        "projects": sorted(projects.values(), key=lambda p: (-p["stars"], p["repo"].lower())),
    }


# ---------- drawing ----------

def svg(w, h, body, label, frame=True):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(label)}">\n'
            f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/></linearGradient>'
            f'<linearGradient id="sun" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="{SUN}"/><stop offset="0.5" stop-color="{ORANGE}"/>'
            f'<stop offset="1" stop-color="{PINK}"/></linearGradient></defs>\n'
            + (f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="url(#bg)" stroke="{LINE}" stroke-width="2"/>\n'
               if frame else "")
            + f'{body}</svg>\n')


def text(x, y, s, size=14, color=TEXT, weight=400, font=SANS, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>\n')


def title(x, y, s):
    return text(x, y, "> " + s.upper(), 13, TEAL, 700, MONO, extra='letter-spacing="2"')


def pixels(x, y, rows, palette, size=6):
    """Pixel art from strings: each character is a palette key, '.' is empty."""
    out = []
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch != ".":
                out.append(f'<rect x="{x + c * size}" y="{y + r * size}" width="{size}" height="{size}" fill="{palette[ch]}"/>')
    return "".join(out) + "\n"


def stats_card(s):
    w, h = 880, 150
    tiles = [(f"{s['merged_upstream']}", "PRs merged upstream"),
             (f"{len(s['projects'])}", "open source projects"),
             (f"{s['contributions_year']:,}", "contributions this year"),
             (f"{s['open_upstream']}", "PRs in review now")]
    body = title(28, 38, "Open source, in numbers")
    tw = (w - 56 - 3 * 16) / 4
    for i, (num, label) in enumerate(tiles):
        x = 28 + i * (tw + 16)
        body += f'<rect x="{x}" y="56" width="{tw}" height="72" rx="10" fill="{BG}" stroke="{LINE}"/>\n'
        body += text(x + 18, 96, num, 30, "url(#sun)" if i == 0 else TEXT, 800, SANS)
        body += text(x + 18, 117, label, 12, MUTED, 400, SANS)
    body += text(w - 28, 38, f"updated {s['updated']}", 11, MUTED, 400, MONO, "end")
    label = ", ".join(f"{n} {l}" for n, l in tiles)
    return svg(w, h, body, label)


ICONS = {
    "knockfirst": (["....kkkk....", "...kddddk...", "..kddddddk..", "..kdddddddk.", "..kddddsddk.",
                    "..kdddddddk.", "..kddddddk..", "..kddddddk..", "..kddddddk..", "kkkkkkkkkkkk"],
                   {"k": PINK, "d": "#5a1d5e", "s": SUN}),
    "subraya": (["............", ".wwwwwwwwww.", "............", "ssssssssssss", "sggggggggggs",
                 "ssssssssssss", "............", ".wwwwwww....", "............", "............"],
                {"w": TEXT, "s": SUN, "g": "#2e6b5e"}),
    "agi-ladder": ([".t........t.", ".tttttttttt.", ".t........t.", ".t........t.", ".tttttttttt.",
                    ".t........t.", ".t........t.", ".tttttttttt.", ".t........t.", ".t........t."],
                   {"t": TEAL}),
    "sound-stickers": (["......o.....", ".....oo..p..", "....ooo...p.", "oooooooo..p.", "oooooooo...p",
                        "oooooooo...p", "oooooooo..p.", "....ooo...p.", ".....oo..p..", "......o....."],
                       {"o": ORANGE, "p": PINK}),
    "resumidor-videos": (["ssssssssss..", "s........s..", "s..pp....s..", "s..ppp...s..", "s..pppp..s..",
                          "s..ppp...s..", "s..pp....s..", "s........s..", "ssssssssss..", "..tttttttt.."],
                         {"s": SUN, "p": PINK, "t": TEAL}),
}


def project_card(name, desc, tag, color):
    w, h = 432, 144
    rows, palette = ICONS[name]
    body = f'<rect x="24" y="34" width="84" height="76" rx="10" fill="{BG}" stroke="{LINE}"/>\n'
    body += pixels(30, 42, rows, palette)
    body += text(126, 52, name, 18, TEXT, 700, MONO)
    for i, line in enumerate(desc):
        body += text(126, 76 + i * 18, line, 13, MUTED)
    body += f'<rect x="126" y="{h - 34}" width="{len(tag) * 7.4 + 20}" height="20" rx="10" fill="none" stroke="{color}"/>\n'
    body += text(136, h - 20, tag, 11, color, 600, MONO)
    return svg(w, h, body, f"{name}: {' '.join(desc)}")


def button(label, sub, primary=False):
    w, h = 205, 64
    fill = "url(#sun)" if primary else BG
    color = BG if primary else TEXT
    body = f'<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="12" fill="{fill}" stroke="{LINE}" stroke-width="2"/>\n'
    body += text(w / 2, 31, label, 17, color, 800, SANS, "middle")
    body += text(w / 2, 48, sub, 11, BG if primary else MUTED, 500, SANS, "middle")
    return svg(w, h, body, f"{label}, {sub}", frame=False)


def support_card():
    w, h = 880, 150
    body = title(28, 38, "Support my work")
    lines = ["Everything here is free and stays free: the tools, the guides, the fixes sent upstream.",
             "Donations buy time for the next one. GitHub Sponsors does not pay out in Honduras yet,",
             "so PayPal is the way that reaches me. One coffee helps more than you think."]
    for i, line in enumerate(lines):
        body += text(28, 72 + i * 22, line, 15, TEXT if i == 0 else MUTED)
    body += f'<rect x="28" y="128" width="200" height="4" rx="2" fill="url(#sun)"/>\n'
    return svg(w, h, body, "Support my work. " + " ".join(lines))


PROJECTS = [
    ("knockfirst", ["Open source alternatives to the apps", "you know, and their AI contribution rules."],
     "LIVE DIRECTORY", PINK),
    ("subraya", ["A few of your book highlights every day,", "spaced with FSRS. Offline, nothing uploaded."],
     "ANDROID + DESKTOP", SUN),
    ("agi-ladder", ["From your first prompt to an organization", "of agents, in five free levels."],
     "FREE GUIDE", TEAL),
    ("sound-stickers", ["WhatsApp stickers with their own sound,", "made in the browser, nothing uploaded."],
     "TRY IT", ORANGE),
    ("resumidor-videos", ["Videos and audio into study notes,", "100% local with Ollama and whisper."],
     "LOCAL AI", SUN),
]


def write(name, content):
    with open(os.path.join(ASSETS, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args(argv)
    os.makedirs(DATA, exist_ok=True)
    stats_path = os.path.join(DATA, "stats.json")
    if args.offline:
        with open(stats_path, encoding="utf-8") as f:
            stats = json.load(f)
    else:
        stats = fetch()
        with open(stats_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(stats, f, indent=1)
            f.write("\n")
    write("stats.svg", stats_card(stats))
    write("support.svg", support_card())
    write("give-3.svg", button("$3", "a coffee"))
    write("give-10.svg", button("$10", "a lunch while I code"))
    write("give-25.svg", button("$25", "a weekend on a new tool", True))
    write("give-any.svg", button("Any amount", "you choose on PayPal"))
    for name, desc, tag, color in PROJECTS:
        write(f"project-{name}.svg", project_card(name, desc, tag, color))
    print(f"{stats['merged_upstream']} merged upstream in {len(stats['projects'])} projects, "
          f"{stats['contributions_year']} contributions this year")


if __name__ == "__main__":
    main()
