"""Generates docs/diagrams/architecture.svg, the high-level architecture diagram.

The diagram is code: edit this file, run it, and commit both files together.

    uv run python docs/diagrams/architecture.py

Names in the diagram match the names in the code (folders, dbt models, assets).
Logos come from docs/diagrams/icons/; their sources are listed in icons/SOURCES.md.

Layout rules, so every connector looks the same:
- A step takes its input from the left: up out of the source zone, then right into the step.
- A step sends its output to the right: out of the step, then down into the target zone.
- Rejected rows leave a step from the bottom.
- Every connector has the same weight, the same arrowhead and the same 20 px offset from a box.
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
ICONS = HERE / "icons"
OUT = HERE / "architecture.svg"

WIDTH, HEIGHT = 1440, 806
FONT = "Segoe UI, Helvetica Neue, Arial, sans-serif"
INK = "#1F2328"
MUTED = "#59636E"
LINE = "#30363D"
ZONE = "#8C959F"
CARD = "#D0D7DE"
BAD = "#C2410C"
DAGSTER = "#4F43DD"
STROKE = 1.5
OFFSET = 20  # distance between a box edge and the connector that turns into it

# Brand colours, from Simple Icons.
BRAND = {
    "python": "#3776AB",
    "dbt": "#FF694B",
    "duckdb": "#1A1A1A",
    "apacheparquet": "#50ABF1",
    "githubactions": "#2088FF",
    "github": "#181717",
}

out: list[str] = []


def add(s: str) -> None:
    out.append(s)


# --- primitives ---------------------------------------------------------------------------
def text(x, y, s, size=12, weight=400, fill=INK, anchor="middle", italic=False):
    style = ' font-style="italic"' if italic else ""
    add(
        f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" fill="{fill}"'
        f' text-anchor="{anchor}"{style}>{escape(s)}</text>'
    )


def lines(x, y, rows, size=11, gap=15, **kw):
    for i, row in enumerate(rows):
        text(x, y + i * gap, row, size=size, **kw)


def box(x, y, w, h, stroke=CARD, dashed=False, radius=8, width=1.2):
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    add(
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{radius}" fill="#FFFFFF"'
        f' stroke="{stroke}" stroke-width="{width}"{dash}/>'
    )


def connector(points, kind="flow", head=True):
    """A connector through `points`. kind: flow, reject or handoff."""
    color = BAD if kind == "reject" else LINE
    dash = {"flow": "", "reject": ' stroke-dasharray="6 4"', "handoff": ' stroke-dasharray="1.5 4"'}[kind]
    marker = f' marker-end="url(#{"bad" if kind == "reject" else "head"})"' if head else ""
    pts = " ".join(f"{x:g},{y:g}" for x, y in points)
    add(
        f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{STROKE}"'
        f' stroke-linejoin="round" stroke-linecap="round"{dash}{marker}/>'
    )


def icon(name, x, y, size=28):
    """A logo, top-left at (x, y), `size` px square."""
    svg = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    if name == "dagster-mark":
        # The official mark keeps its own colours and viewBox.
        view = re.search(r'viewBox="([^"]+)"', svg).group(1)
        paths = "".join(re.findall(r"<path [^>]+/>", svg))
        add(f'<svg x="{x:g}" y="{y:g}" width="{size}" height="{size}" viewBox="{view}">{paths}</svg>')
        return
    d = re.search(r'<path d="([^"]+)"', svg).group(1)
    if name == "duckdb":
        # DuckDB's mark is a dark disc with a cut-out duck; the cut-out shows its yellow.
        add(f'<circle cx="{x + size / 2:g}" cy="{y + size / 2:g}" r="{size * 0.42:g}" fill="#FFF000"/>')
    add(f'<path transform="translate({x:g} {y:g}) scale({size / 24:g})" d="{d}" fill="{BRAND[name]}"/>')


def person(cx, cy, rows):
    add(f'<circle cx="{cx}" cy="{cy - 12}" r="8" fill="none" stroke="{INK}" stroke-width="{STROKE}"/>')
    add(
        f'<path d="M{cx - 14} {cy + 14} q0 -16 14 -16 q14 0 14 16" fill="none"'
        f' stroke="{INK}" stroke-width="{STROKE}"/>'
    )
    lines(cx, cy + 32, rows, size=12, gap=15, weight=600)


def file_card(x, y, title, sub):
    """A source file: a page with a folded corner."""
    add(
        f'<path d="M{x} {y} h20 l8 8 v28 h-28 z M{x + 20} {y} v8 h8" fill="#F6F8FA"'
        f' stroke="{ZONE}" stroke-width="1.2" stroke-linejoin="round"/>'
    )
    text(x + 14, y + 27, "CSV", size=8, weight=600, fill=MUTED)
    text(x + 40, y + 15, title, size=13, weight=600, anchor="start")
    text(x + 40, y + 31, sub, size=11, fill=MUTED, anchor="start")


def card(x, y, logos, title, notes, stroke=CARD):
    """A component card: logos, a title and two short notes. Steps and Dagster share it."""
    cx = x + STEP_W / 2
    box(x, y, STEP_W, STEP_H, stroke=stroke, width=1.4 if stroke != CARD else 1.2)
    total = len(logos) * 28 + (len(logos) - 1) * 10
    for i, name in enumerate(logos):
        icon(name, cx - total / 2 + i * 38, y + 10)
    text(cx, y + 58, title, size=13, weight=700)
    lines(cx, y + 74, notes, size=10.5, gap=13, fill=MUTED)


def lane_divider(x):
    add(
        f'<line x1="{x}" y1="64" x2="{x}" y2="{LEGEND_Y - 24}" stroke="{INK}" stroke-width="2.4"'
        ' stroke-dasharray="0.1 14" stroke-linecap="round"/>'
    )


# --- grid ---------------------------------------------------------------------------------
# Processing steps: equal width, equal gaps.
STEP_W, STEP_H, STEP_Y = 164, 96, 132
STEP_MID = STEP_Y + STEP_H / 2
STEPS_X = {"ingest": 320, "clean": 580, "model": 840}  # left edges, 96 px apart

# Storage zones: equal width, equal gaps. Chosen so every connector lands inside its zone.
ZONE_W, ZONE_H, ZONE_Y = 142, 128, 304
ZONES_X = {"landing": 288, "bronze": 440, "quarantine": 592, "silver": 744, "gold": 896}
STORE = (272, 290, 782, 214)  # x, y, w, h
ROW_MID = ZONE_Y + ZONE_H / 2

# Dagster's boundary: everything inside it is run by Dagster.
BOUND = (258, 108, 810, 462)
# The Dagster card sits on the boundary's bottom edge.
ORCH_X = BOUND[0] + BOUND[2] / 2 - STEP_W / 2
ORCH_Y = BOUND[1] + BOUND[3] - STEP_H / 2
ORCH_MID = ORCH_Y + STEP_H / 2 + 14  # below the boundary line, so the two never overlap

LEGEND_Y = 702  # top of the legend band

SERVE_X, SERVE_W, SERVE_H, PERSON_X = 1122, 156, 60, 1362


def left(step):
    return STEPS_X[step]


def right(step):
    return STEPS_X[step] + STEP_W


# --- canvas -------------------------------------------------------------------------------
add(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}"'
    f' viewBox="0 0 {WIDTH} {HEIGHT}" font-family="{FONT}">'
)
add("<title>Occupancy data platform: high-level architecture</title>")
marker = (
    '<marker id="{id}" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="10" markerHeight="10"'
    ' markerUnits="userSpaceOnUse" orient="auto"><path d="M0 1 L10 5 L0 9 z" fill="{fill}"/></marker>'
)
add("<defs>" + marker.format(id="head", fill=LINE) + marker.format(id="bad", fill=BAD) + "</defs>")
add(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#FFFFFF"/>')

lane_divider(242)
lane_divider(1090)
text(24, 44, "DATA SOURCES", size=15, weight=700, anchor="start")
text(262, 44, "DATA PIPELINE", size=15, weight=700, anchor="start")
text(1106, 44, "SERVING", size=15, weight=700, anchor="start")

# --- Dagster boundary (drawn first, so everything sits on top of it) ----------------------
bx, by, bw, bh = BOUND
add(
    f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="12" fill="#F7F6FE"'
    f' stroke="{DAGSTER}" stroke-width="1.2" stroke-dasharray="6 4"/>'
)

# --- sources ------------------------------------------------------------------------------
sources = [
    ("Badge export", "swipes, from access control"),
    ("Reader map", "reader → site, entrance?"),
    ("Office closures", "dates and reasons"),
    ("HR headcount", "people assigned, weekly"),
]
first = ROW_MID - 18 - 1.5 * 56
for i, (title, sub) in enumerate(sources):
    file_card(24, first + i * 56, title, sub)
ticks = [first + 18 + i * 56 for i in range(4)]
add(
    f'<path d="M204 {ticks[0]} h10 V{ticks[-1]} h-10 M204 {ticks[1]} h10 M204 {ticks[2]} h10"'
    f' fill="none" stroke="{LINE}" stroke-width="{STROKE}"/>'
)
lines(
    24,
    ticks[-1] + 46,
    ["Ontario public holidays are", "computed by rule in Python."],
    fill=MUTED,
    anchor="start",
)

# --- storage ------------------------------------------------------------------------------
sx, sy, sw, sh = STORE
box(sx, sy, sw, sh, stroke=LINE, radius=4, width=1.4)
zone_text = {
    "landing": ("LANDING", ["data/landing/", "files as received"]),
    "bronze": ("BRONZE", ["raw rows, Parquet", "ids pseudonymised", "file hash, line no."]),
    "quarantine": ("QUARANTINE", ["broken rows,", "with the reason", "and line number"]),
    "silver": ("SILVER", ["stg_badge_events", "local Toronto date", "entrances, employees"]),
    "gold": (
        "GOLD",
        ["fact_daily_attendance", "dim_site · dim_date", "dim_headcount (SCD2)", "mart_site_attendance"],
    ),
}
for key, zx in ZONES_X.items():
    title, rows = zone_text[key]
    colour = BAD if key == "quarantine" else ZONE
    box(zx, ZONE_Y, ZONE_W, ZONE_H, stroke=colour, dashed=True, radius=4)
    text(zx + ZONE_W / 2, ZONE_Y + 26, title, size=13, weight=700, fill=BAD if key == "quarantine" else INK)
    lines(zx + ZONE_W / 2, ZONE_Y + 50, rows, fill=MUTED)

# Sources into landing, drawn after the storage box so the arrowhead stays on top.
connector([(214, ROW_MID), (ZONES_X["landing"], ROW_MID)])

label = "STORAGE: Parquet files + DuckDB warehouse"
icon("apacheparquet", 498, sy + sh - 44)
icon("duckdb", 534, sy + sh - 44)
text(574, sy + sh - 24, label, size=14, weight=700, anchor="start")

# --- processing steps ---------------------------------------------------------------------
steps = {
    "ingest": (["python"], "Ingest", ["pseudonymise · fingerprint", "skip files already loaded"]),
    "clean": (
        ["dbt", "duckdb"],
        "Clean & standardise",
        ["parse · time zone · dedupe", "quarantine broken rows"],
    ),
    "model": (["dbt", "duckdb"], "Model & test", ["star schema · normal weeks", "medians · quality gates"]),
}
for key, (logos, title, notes) in steps.items():
    card(STEPS_X[key], STEP_Y, logos, title, notes)


# Connector labels sit halfway between the steps and the storage box.
LABEL_Y = (STEP_Y + STEP_H + STORE[1]) / 2 + 4


def into(step):
    """Up out of the source zone, then right into the step."""
    x = left(step) - OFFSET
    connector([(x, ZONE_Y), (x, STEP_MID), (left(step), STEP_MID)])


def out_of(step):
    """Right out of the step, then down into the target zone."""
    x = right(step) + OFFSET
    connector([(right(step), STEP_MID), (x, STEP_MID), (x, ZONE_Y)])
    return x


for step_key in steps:
    into(step_key)
    x = out_of(step_key)
    if step_key == "clean":
        text(x - 6, LABEL_Y, "clean rows", size=11, fill=MUTED, anchor="end")

# Rejected rows leave the clean step from the bottom.
qx = ZONES_X["quarantine"] + ZONE_W / 2
connector([(qx, STEP_Y + STEP_H), (qx, ZONE_Y)], kind="reject")
text(qx - 6, LABEL_Y, "bad rows", size=11, fill=BAD, anchor="end")

# --- orchestration ------------------------------------------------------------------------
card(
    ORCH_X,
    ORCH_Y,
    ["dagster-mark"],
    "Orchestrate",
    ["weekly schedule · file sensor", "partitions · asset checks"],
    stroke=DAGSTER,
)


# --- serving ------------------------------------------------------------------------------
def serving(mid, title_rows, caption, person_rows, logo=None):
    top = mid - SERVE_H / 2
    box(SERVE_X, top, SERVE_W, SERVE_H)
    if logo:
        icon(logo, SERVE_X + 12, mid - 14)
        lines(SERVE_X + 50, mid - 3, title_rows, size=12, gap=16, weight=600, anchor="start")
    else:
        lines(SERVE_X + SERVE_W / 2, mid - 3, title_rows, size=12, gap=16, weight=600)
    text(SERVE_X + SERVE_W / 2, top + SERVE_H + 18, caption, size=11, fill=MUTED)
    connector([(SERVE_X + SERVE_W, mid), (PERSON_X - 30, mid)])
    person(PERSON_X, mid + 4, person_rows)


# dbt docs, generated from the dbt project
DOCS_MID = 82
mx = left("model") + STEP_W / 2
connector([(mx, STEP_Y), (mx, DOCS_MID), (SERVE_X, DOCS_MID)])
text((mx + SERVE_X) / 2, DOCS_MID - 8, "dbt docs generate", size=11, fill=MUTED)
serving(DOCS_MID, ["Lineage and", "data dictionary"], "dbt docs on GitHub Pages", ["Reviewer"], logo="github")

# The attendance mart, handed to the Lease Consolidation Engine
connector([(ZONES_X["gold"] + ZONE_W, ROW_MID), (SERVE_X, ROW_MID)], kind="handoff")
serving(
    ROW_MID, ["Lease Consolidation", "Engine"], "peak % and quietest-day % per site", ["Real estate", "lead"]
)

# Dagster UI
connector([(ORCH_X + STEP_W, ORCH_MID), (SERVE_X, ORCH_MID)])
serving(ORCH_MID, ["Dagster UI", "runs and checks"], "run history, asset checks", ["Data", "engineer"])

# --- CI ----------------------------------------------------------------------------------
CI_Y = ORCH_Y + STEP_H / 2 + 40
icon("githubactions", 274, CI_Y, 26)
text(308, CI_Y + 11, "On every push: GitHub Actions", size=12, weight=700, anchor="start")
text(308, CI_Y + 27, "ruff · pytest · dbt build (models and tests)", size=11, fill=MUTED, anchor="start")

# --- legend -------------------------------------------------------------------------------
add(f'<line x1="24" y1="{LEGEND_Y}" x2="{WIDTH - 24}" y2="{LEGEND_Y}" stroke="{CARD}" stroke-width="1"/>')
HEAD_Y = LEGEND_Y + 24
text(24, HEAD_Y, "TOOLS", size=11, weight=700, fill=MUTED, anchor="start")
text(1106, HEAD_Y, "LINES", size=11, weight=700, fill=MUTED, anchor="start")

# Tools: each logo with its name, in equal-width columns.
tools = [
    ("python", "Python"),
    ("dbt", "dbt"),
    ("duckdb", "DuckDB"),
    ("apacheparquet", "Apache Parquet"),
    ("dagster-mark", "Dagster"),
    ("github", "GitHub Pages"),
    ("githubactions", "GitHub Actions"),
]
tx, ty = 24, HEAD_Y + 14
for name, label in tools:
    icon(name, tx, ty, 22)
    text(tx + 30, ty + 16, label, size=12, weight=600, anchor="start")
    tx += 150

# Lines: one per row.
LX, ly = 1106, HEAD_Y + 22
connector([(LX, ly), (LX + 34, ly)])
text(LX + 42, ly + 4, "data flow", size=11, fill=MUTED, anchor="start")
connector([(LX + 124, ly), (LX + 158, ly)], kind="reject")
text(LX + 166, ly + 4, "rejected rows", size=11, fill=MUTED, anchor="start")
connector([(LX, ly + 22), (LX + 34, ly + 22)], kind="handoff")
text(LX + 42, ly + 26, "hand-off (export, not a live connection)", size=11, fill=MUTED, anchor="start")
add(
    f'<rect x="{LX}" y="{ly + 37}" width="34" height="14" rx="4" fill="#F7F6FE"'
    f' stroke="{DAGSTER}" stroke-width="1.2" stroke-dasharray="6 4"/>'
)
text(LX + 42, ly + 48, "run by Dagster", size=11, fill=MUTED, anchor="start")

text(
    24,
    HEIGHT - 14,
    "All data is invented. Names match the code.",
    size=11,
    fill=MUTED,
    anchor="start",
    italic=True,
)

add("</svg>")
OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote {OUT.relative_to(HERE.parent.parent)}")
