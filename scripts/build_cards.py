"""Render the profile's SVG cards from data.json plus live GitHub counts.

Run locally or from the daily GitHub Action:  python scripts/build_cards.py
Writes assets/*.svg. Only the standard library is used.
"""

import json
import os
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = "czhang06"

BG, PANEL, BORDER = "#0b0f14", "#111821", "#223042"
TEXT, MUTED, DIM = "#e6edf3", "#8b949e", "#4b5563"
GREEN, AMBER, BLUE, RED, PURPLE = "#3fb950", "#e3b341", "#58a6ff", "#f778ba", "#a371f7"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
LS15 = 'letter-spacing="1.5"'
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def gh(path):
    req = urllib.request.Request(f"https://api.github.com/{path}",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-cards"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def live_counts():
    """Public counts that change on their own; fall back to the last build if the API fails."""
    cache = ROOT / "assets" / "counts.json"
    try:
        counts = {
            "commits": gh(f"search/commits?q=author:{USER}&per_page=1")["total_count"],
            "prs": gh(f"search/issues?q=author:{USER}+type:pr&per_page=1")["total_count"],
            "upstream": gh(f"search/issues?q=author:{USER}+type:pr+org:apache&per_page=1")["total_count"],
            "repos": gh(f"users/{USER}")["public_repos"],
        }
        cache.write_text(json.dumps(counts))
    except Exception as e:  # rate limit or offline: keep the last numbers
        print("GitHub API failed, using cached counts:", e)
        counts = json.loads(cache.read_text())
    return counts


def fmt(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


def svg(w, h, body, extra_css=""):
    if os.environ.get("STATIC"):
        extra_css += "*{animation:none!important;opacity:1!important}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<style>
 .m{{font-family:{MONO}}} .s{{font-family:{SANS}}}
 @keyframes blink{{0%,50%{{opacity:1}}50.01%,100%{{opacity:0}}}}
 @keyframes rise{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
 @keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
 @keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}
 .cur{{animation:blink 1.1s steps(1) infinite}}
 .rise{{opacity:0;animation:rise .6s ease-out forwards}}
 .bar{{transform-box:fill-box;transform-origin:left;animation:grow 1s ease-out forwards}}
 .dot{{animation:pulse 1.6s ease-in-out infinite}}
 @media (prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important}}}}
 {extra_css}
</style>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
{body}
</svg>
"""


def t(x, y, s, size=14, fill=TEXT, cls="m", weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>')


def banner(d):
    w, h = 900, 210
    lines = [
        ("$ whoami", GREEN),
        (d["name"], TEXT),
        ("$ cat focus.txt", GREEN),
        (d["tagline"], MUTED),
        ("$ ls ./now", GREEN),
        ("   ".join(i["title"].split()[-1].lower() + "/" for i in d["now"]["items"]), BLUE),
    ]
    body = [f'<rect x="1" y="1" width="{w - 2}" height="34" rx="12" fill="{PANEL}"/>',
            f'<rect x="1" y="22" width="{w - 2}" height="13" fill="{PANEL}"/>']
    for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        body.append(f'<circle cx="{22 + i * 20}" cy="18" r="6" fill="{c}"/>')
    body.append(t(w / 2, 23, f"{USER} — zsh", 12, MUTED, anchor="middle"))
    y = 64
    for i, (s, c) in enumerate(lines):
        size = 22 if i == 1 else 14
        weight = 700 if i == 1 else 400
        body.append(f'<g class="rise" style="animation-delay:{i * .35:.2f}s">{t(28, y, s, size, c, weight=weight)}</g>')
        y += 30 if i == 1 else 24
    body.append(f'<rect class="cur" x="28" y="{y - 14}" width="9" height="17" fill="{GREEN}"/>')
    return svg(w, h, "\n".join(body))


def stats(c):
    w, h = 900, 96
    cells = [(fmt(c["commits"]), "PUBLIC COMMITS", GREEN), (str(c["prs"]), "PULL REQUESTS", BLUE),
             (str(c["upstream"]), "PRS TO APACHE", AMBER), (str(c["repos"]), "PUBLIC REPOS", RED)]
    body, cw = [], w / len(cells)
    for i, (v, label, col) in enumerate(cells):
        x = i * cw + 28
        if i:
            body.append(f'<line x1="{i * cw}" y1="20" x2="{i * cw}" y2="{h - 20}" stroke="{BORDER}"/>')
        body.append(f'<g class="rise" style="animation-delay:{i * .15:.2f}s">'
                    f'{t(x, 52, v, 30, col, weight=700)}{t(x, 74, label, 11, MUTED, extra=LS15)}</g>')
    body.append(t(w - 14, h - 8, f"auto-updated {date.today():%Y-%m-%d}", 9, DIM, anchor="end"))
    return svg(w, h, "\n".join(body))


def now_card(d):
    items = d["now"]["items"]
    w, h = 900, 70 + 112 * len(items)
    body = [t(28, 40, "> NOW BUILDING", 13, GREEN, extra='letter-spacing="2"'),
            t(w - 28, 40, f"stats as of {d['now']['updated']}", 11, DIM, anchor="end")]
    y = 64
    for it in items:
        live = it["status"] == "LIVE"
        col = {"LIVE": GREEN, "MERGED": PURPLE}.get(it["status"], AMBER)
        body.append(f'<rect x="20" y="{y}" width="{w - 40}" height="98" rx="8" fill="{PANEL}" stroke="{BORDER}"/>')
        body.append(f'<circle class="{"dot" if live else ""}" cx="40" cy="{y + 24}" r="5" fill="{col}"/>')
        body.append(t(54, y + 29, it["title"], 17, TEXT, "s", 700))
        tw = 54 + len(it["title"]) * 9.6 + 14
        body.append(f'<rect x="{tw}" y="{y + 14}" width="{len(it["status"]) * 7.6 + 14}" height="20" rx="10" '
                    f'fill="none" stroke="{col}"/>')
        body.append(t(tw + 7, y + 28, it["status"], 10, col, extra='letter-spacing="1"'))
        body.append(t(54, y + 50, it["line"], 13, MUTED, "s"))
        sx = 54
        for v, label in it["stats"]:
            body.append(t(sx, y + 80, v, 17, TEXT, weight=700))
            body.append(t(sx + len(v) * 10.5 + 8, y + 80, label, 12, MUTED, "s"))
            sx += len(v) * 10.5 + len(label) * 6.4 + 40
        y += 112
    return svg(w, h, "\n".join(body))


def compare_rows(cmp_):
    """Before/after bars, for projects with a benchmark."""
    (bl, bv), (al, av) = cmp_["before"], cmp_["after"]
    top = max(bv, av)
    bw = lambda v: max(6, 230 * v / top)
    body = []
    body.append(t(22, 120, cmp_["label"].upper(), 9.5, DIM, extra='letter-spacing="1.2"'))
    for i, (lab, v, col) in enumerate([(bl, bv, DIM), (al, av, GREEN)]):
        yy = 132 + i * 24
        body.append(t(22, yy + 12, lab, 11, MUTED))
        body.append(f'<rect class="bar" style="animation-delay:{.2 + i * .3:.1f}s" x="130" y="{yy + 2}" '
                    f'width="{bw(v):.1f}" height="13" rx="3" fill="{col}"/>')
        num = f"{v:g}{cmp_['unit']}"
        body.append(t(130 + bw(v) + 8, yy + 13, num, 11.5, TEXT if i else MUTED, weight=700 if i else 400))
    return body


def point_rows(points):
    """Up to three short facts, for projects without a benchmark."""
    body = []
    for i, s in enumerate(points):
        y = 122 + i * 24
        body.append(f'<rect x="22" y="{y - 8}" width="7" height="7" rx="2" fill="{GREEN}"/>')
        body.append(t(38, y, s, 12.5, TEXT, "s"))
    return body


def project_card(p):
    w, h = 440, 230
    body = [t(22, 38, p["name"], 19, TEXT, "s", 700)]
    x = 22
    for s in p["stack"]:
        sw = len(s) * 6.6 + 16
        body.append(f'<rect x="{x}" y="50" width="{sw}" height="20" rx="10" fill="{PANEL}" stroke="{BORDER}"/>')
        body.append(t(x + 8, 64, s, 10.5, MUTED))
        x += sw + 6
    body.append(t(22, 92, p["blurb"], 12, MUTED, "s"))
    body += compare_rows(p["compare"]) if "compare" in p else point_rows(p["points"])
    body.append(f'<line x1="22" y1="190" x2="{w - 22}" y2="190" stroke="{BORDER}"/>')
    body.append(t(22, 214, p["metric"][0], 14, AMBER, weight=700))
    body.append(t(22 + len(p["metric"][0]) * 8.6 + 10, 214, p["metric"][1], 10.5, MUTED, "s"))
    return svg(w, h, "\n".join(body))


def open_source(d):
    """Every PR I opened on someone else's repo, open or merged (closed-unmerged ones are skipped).

    Writes assets/oss.json (the website reads it) and the table between the oss markers in README.md.
    """
    cache = ROOT / "assets" / "oss.json"
    try:
        items = gh(f"search/issues?q=author:{USER}+type:pr+-user:{USER}&sort=created&order=desc&per_page=100")["items"]
    except Exception as e:
        print("GitHub API failed, keeping the last open-source list:", e)
        return json.loads(cache.read_text())
    notes = d.get("oss_notes", {})
    prs = []
    for i in items:
        repo = i["repository_url"].split("/repos/")[1]
        merged = i["pull_request"].get("merged_at")
        if i["state"] == "closed" and not merged:
            continue
        key = f"{repo}#{i['number']}"
        note = notes.get(key, {})
        prs.append({"repo": repo, "project": d.get("oss_projects", {}).get(repo, repo), "number": i["number"], "url": i["html_url"],
                    "status": "merged" if merged else "open",
                    "date": (merged or i["created_at"])[:10],
                    "title": note.get("summary", i["title"]), "lang": note.get("lang", "")})
    cache.write_text(json.dumps(prs, indent=1))
    return prs


def oss_table(prs):
    rows = ["| Project | What I fixed | Status |", "|---|---|---|"]
    icon = {"merged": "🟣 merged", "open": "🟡 in review"}
    for p in prs:
        lang = f" · {p['lang']}" if p["lang"] else ""
        rows.append(f"| **{p['project']}**{lang} | {p['title']} · [#{p['number']}]({p['url']}) | {icon[p['status']]} |")
    return rows


def readme_oss(prs):
    """Merged PRs in the open; PRs still in review behind a click-to-expand section."""
    merged = [p for p in prs if p["status"] == "merged"]
    waiting = [p for p in prs if p["status"] == "open"]
    rows = oss_table(merged) if merged else []
    if waiting:
        # GitHub needs the blank lines to render a markdown table inside <details>
        rows += ["", "<details>", f"<summary>In review ({len(waiting)})</summary>", "", *oss_table(waiting), "", "</details>"]
    readme = ROOT / "README.md"
    s = readme.read_text(encoding="utf-8")
    a, b = "<!-- oss:start -->", "<!-- oss:end -->"
    if a in s and b in s:
        s = s[: s.index(a) + len(a)] + "\n" + "\n".join(rows) + "\n" + s[s.index(b):]
        readme.write_text(s, encoding="utf-8")


def main():
    d = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    readme_oss(open_source(d))
    files = {"banner.svg": banner(d), "stats.svg": stats(live_counts()), "now.svg": now_card(d)}
    for p in d["projects"]:
        files[f"{p['slug']}.svg"] = project_card(p)
    for name, s in files.items():
        (out / name).write_text(s, encoding="utf-8")
    print("wrote", ", ".join(files))


if __name__ == "__main__":
    main()
