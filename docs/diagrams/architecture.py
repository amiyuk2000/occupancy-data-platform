"""Generates docs/diagrams/architecture.svg, the high-level architecture diagram.

The diagram is code: edit this file, run it, and commit both files together.

    uv run python docs/diagrams/architecture.py

Names in the diagram match the names in the code (folders, dbt models, assets).
Logos come from docs/diagrams/icons/; their sources are listed in icons/SOURCES.md.
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
ICONS = HERE / "icons"
OUT = HERE / "architecture.svg"

WIDTH, HEIGHT = 1440, 760
FONT = "Segoe UI, Helvetica Neue, Arial, sans-serif"
INK = "#1F2328"
MUTED = "#59636E"
LINE = "#30363D"
ZONE = "#8C959F"
BAD = "#C2410C"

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


def text(x, y, s, size=13, weight=400, fill=INK, anchor="middle", italic=False):
    style = ' font-style="italic"' if italic else ""
    add(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}"{style}>{escape(s)}</text>'
    )


def lines(x, y, rows, size=12, gap=16, **kw):
    for i, row in enumerate(rows):
        text(x, y + i * gap, row, size=size, **kw)


def icon(name, x, y, size=30):
    """A Simple Icons logo, top-left at (x, y)."""
    svg = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    d = re.search(r'<path d="([^"]+)"', svg).group(1)
    scale = size / 24
    if name == "duckdb":
        # DuckDB's mark is a dark disc with a cut-out duck; the cut-out shows its yellow.
        add(f'<circle cx="{x + size / 2}" cy="{y + size / 2}" r="{size * 0.42}" fill="#FFF000"/>')
    add(f'<path transform="translate({x} {y}) scale({scale})" d="{d}" fill="{BRAND[name]}"/>')


def dagster_logo(x, y, width=150):
    """The official Dagster logo (mark and wordmark), top-left at (x, y)."""
    svg = (ICONS / "dagster.svg").read_text(encoding="utf-8")
    paths = "".join(re.findall(r"<path [^>]+/>", svg))
    height = width * 48 / 223
    add(f'<svg x="{x}" y="{y}" width="{width}" height="{height}" viewBox="0 0 223 48">{paths}</svg>')


def arrow(points, dashed=False, color=LINE, head=True, dotted=False):
    pts = " ".join(f"{px},{py}" for px, py in points)
    dash = ' stroke-dasharray="7 5"' if dashed else ' stroke-dasharray="2 4"' if dotted else ""
    marker = f' marker-end="url(#{"bad" if color == BAD else "head"})"' if head else ""
    add(
        f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.6"'
        f' stroke-linejoin="round"{dash}{marker}/>'
    )


def box(x, y, w, h, dashed=False, stroke=ZONE, fill="#FFFFFF", radius=6):
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    add(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"'
        f' stroke="{stroke}" stroke-width="1.3"{dash}/>'
    )


def file_card(x, y, title, sub):
    """A source file: a page with a folded corner."""
    add(
        f'<path d="M{x} {y} h20 l8 8 v28 h-28 z M{x + 20} {y} v8 h8" fill="#F6F8FA"'
        f' stroke="{ZONE}" stroke-width="1.3" stroke-linejoin="round"/>'
    )
    text(x + 14, y + 27, "CSV", size=8, weight=600, fill=MUTED)
    text(x + 40, y + 15, title, size=13, weight=600, anchor="start")
    text(x + 40, y + 31, sub, size=11, fill=MUTED, anchor="start")


def person(cx, cy, label_rows):
    add(f'<circle cx="{cx}" cy="{cy - 14}" r="9" fill="none" stroke="{INK}" stroke-width="1.6"/>')
    add(
        f'<path d="M{cx - 16} {cy + 14} q0 -18 16 -18 q16 0 16 18" fill="none"'
        f' stroke="{INK}" stroke-width="1.6"/>'
    )
    lines(cx, cy + 34, label_rows, size=12, weight=600)


def step(cx, y, logos, title, notes, w=176):
    """A processing step: logos, a title and short notes."""
    x = cx - w / 2
    box(x, y, w, 96, stroke="#D0D7DE", fill="#FFFFFF", radius=8)
    total = len(logos) * 30 + (len(logos) - 1) * 10
    for i, name in enumerate(logos):
        icon(name, cx - total / 2 + i * 40, y + 10)
    text(cx, y + 58, title, size=13, weight=700)
    lines(cx, y + 74, notes, size=10.5, gap=13, fill=MUTED)


def lane_divider(x):
    add(
        f'<line x1="{x}" y1="70" x2="{x}" y2="{HEIGHT - 40}" stroke="{INK}" stroke-width="2.4"'
        ' stroke-dasharray="0.1 14" stroke-linecap="round"/>'
    )


# --- canvas -------------------------------------------------------------------------------
add(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}"'
    f' viewBox="0 0 {WIDTH} {HEIGHT}" font-family="{FONT}">'
)
add("<title>Occupancy data platform: high-level architecture</title>")
add(
    "<defs>"
    f'<marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8"'
    f' orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{LINE}"/></marker>'
    f'<marker id="bad" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8"'
    f' orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{BAD}"/></marker>'
    "</defs>"
)
add(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#FFFFFF"/>')

# Lanes
SRC_X, PIPE_X, SERVE_X = 24, 262, 1100
lane_divider(244)
lane_divider(1082)
text(SRC_X, 52, "DATA SOURCES", size=15, weight=700, anchor="start")
text(PIPE_X, 52, "DATA PIPELINE", size=15, weight=700, anchor="start")
text(SERVE_X, 52, "SERVING", size=15, weight=700, anchor="start")

# --- sources ------------------------------------------------------------------------------
file_card(SRC_X, 250, "Badge export", "swipes, from access control")
file_card(SRC_X, 306, "Reader map", "reader → site, entrance?")
file_card(SRC_X, 362, "Office closures", "dates and reasons")
file_card(SRC_X, 418, "HR headcount", "people assigned, weekly")
add(f'<line x1="214" y1="268" x2="214" y2="436" stroke="{LINE}" stroke-width="1.6"/>')
for y in (268, 324, 380, 436):
    add(f'<line x1="206" y1="{y}" x2="214" y2="{y}" stroke="{LINE}" stroke-width="1.6"/>')
arrow([(214, 352), (282, 352)])
text(SRC_X, 488, "Ontario public holidays are", size=11, fill=MUTED, anchor="start")
text(SRC_X, 503, "computed by rule in Python.", size=11, fill=MUTED, anchor="start")

# --- storage ------------------------------------------------------------------------------
ZONE_Y, ZONE_H, ZONE_W = 300, 128, 142
zones = {
    "landing": 292,
    "bronze": 444,
    "quarantine": 596,
    "silver": 748,
    "gold": 900,
}
box(276, 286, 784, 210, stroke=LINE, fill="#FFFFFF", radius=2)
zone_text = {
    "landing": ("LANDING", ["data/landing/", "files as received"]),
    "bronze": ("BRONZE", ["raw rows, Parquet", "ids pseudonymised", "file hash, line no."]),
    "quarantine": ("QUARANTINE", ["broken rows", "with reason and", "line number"]),
    "silver": ("SILVER", ["stg_badge_events", "local Toronto date", "entrances, employees"]),
    "gold": (
        "GOLD",
        ["fact_daily_attendance", "dim_site · dim_date", "dim_headcount (SCD2)", "mart_site_attendance"],
    ),
}
for key, zx in zones.items():
    title, rows = zone_text[key]
    bad = key == "quarantine"
    box(zx, ZONE_Y, ZONE_W, ZONE_H, dashed=True, stroke=BAD if bad else ZONE, radius=2)
    text(zx + ZONE_W / 2, ZONE_Y + 26, title, size=13, weight=700, fill=BAD if bad else INK)
    lines(zx + ZONE_W / 2, ZONE_Y + 50, rows, size=11, gap=15, fill=MUTED)

icon("apacheparquet", 492, 448, 30)
icon("duckdb", 530, 448, 30)
text(572, 470, "STORAGE: Parquet files + DuckDB warehouse", size=14, weight=700, anchor="start")

# --- processing steps ---------------------------------------------------------------------
STEP_Y = 120
step(440, STEP_Y, ["python"], "Ingest", ["pseudonymise · fingerprint", "skip files already loaded"])
step(
    668,
    STEP_Y,
    ["dbt", "duckdb"],
    "Clean & standardise",
    ["parse · time zone · dedupe", "quarantine broken rows"],
)
step(
    926, STEP_Y, ["dbt", "duckdb"], "Model & test", ["star schema · normal weeks", "medians · quality gates"]
)

landing_c, bronze_c, quar_c, silver_c, gold_c = (zx + ZONE_W / 2 for zx in zones.values())
# landing -> ingest -> bronze
arrow([(landing_c - 30, ZONE_Y), (landing_c - 30, 168), (352, 168)])
arrow([(528, 168), (bronze_c + 30, 168), (bronze_c + 30, ZONE_Y)])
# bronze -> clean -> quarantine / silver
arrow([(bronze_c - 30, ZONE_Y), (bronze_c - 30, 250), (580, 250), (580, 216)], head=True)
arrow([(668, 216), (668, 258), (quar_c, 258), (quar_c, ZONE_Y)], dashed=True, color=BAD)
text(quar_c + 6, 280, "bad rows", size=11, fill=BAD, anchor="start")
arrow([(756, 168), (silver_c - 20, 168), (silver_c - 20, ZONE_Y)])
text(silver_c - 26, 286 - 6, "clean rows", size=11, fill=MUTED, anchor="end")
# silver -> model -> gold
arrow([(silver_c + 30, ZONE_Y), (silver_c + 30, 250), (848, 250), (848, 216)])
arrow([(1014, 168), (gold_c + 40, 168), (gold_c + 40, ZONE_Y)])

# --- orchestration and CI -----------------------------------------------------------------
# Dagster runs every step: the bracket spans the whole pipeline, as in the storage box above.
ORCH_Y = 580
arrow([(262, STEP_Y), (262, ORCH_Y), (588, ORCH_Y)], head=False)
arrow([(748, ORCH_Y), (1068, ORCH_Y), (1068, STEP_Y)], head=False)
box(588, ORCH_Y - 40, 160, 80, stroke="#D0D7DE", radius=8)
dagster_logo(598, ORCH_Y - 15, 140)
text(668, ORCH_Y + 62, "Orchestrate", size=14, weight=700)
lines(
    668,
    ORCH_Y + 80,
    ["weekly schedule · file sensor", "weekly partitions · asset checks"],
    size=11,
    gap=15,
    fill=MUTED,
)

icon("githubactions", 282, 692, 26)
text(316, 703, "On every push: GitHub Actions", size=12, weight=700, anchor="start")
text(316, 719, "ruff · pytest · dbt build (models and tests)", size=11, fill=MUTED, anchor="start")

# --- serving ------------------------------------------------------------------------------
# dbt docs on GitHub Pages, from the dbt project
arrow([(926, STEP_Y), (926, 96), (1120, 96)])
text(1000, 88, "dbt docs generate", size=11, fill=MUTED)
box(1122, 68, 150, 60, stroke="#D0D7DE", radius=8)
icon("github", 1134, 84, 28)
lines(1172, 93, ["Lineage and", "data dictionary"], size=11.5, gap=15, weight=600, anchor="start")
text(1197, 146, "dbt docs on GitHub Pages", size=11, fill=MUTED)
arrow([(1272, 98), (1318, 98)])
person(1360, 104, ["Reviewer"])

# Lease Consolidation Engine, from the mart (a hand-off, not a live connection)
arrow([(gold_c + ZONE_W / 2, 364), (1120, 364)], dotted=True)
box(1122, 334, 150, 60, stroke="#D0D7DE", radius=8)
lines(1197, 359, ["Lease Consolidation", "Engine"], size=12, gap=16, weight=600)
arrow([(1272, 364), (1318, 364)])
person(1360, 370, ["Real estate", "lead"])
lines(1197, 412, ["peak % and quietest-day %", "per site"], size=11, gap=14, fill=MUTED)

# Dagster UI, from the orchestrator
arrow([(748, ORCH_Y + 20), (1120, ORCH_Y + 20)])
box(1122, ORCH_Y - 10, 150, 60, stroke="#D0D7DE", radius=8)
lines(1197, ORCH_Y + 15, ["Dagster UI", "runs and checks"], size=12, gap=16, weight=600)
arrow([(1272, ORCH_Y + 20), (1318, ORCH_Y + 20)])
person(1360, ORCH_Y + 26, ["Data", "engineer"])

# --- legend and footer --------------------------------------------------------------------
LX, LY = 1100, 690
arrow([(LX, LY), (LX + 36, LY)])
text(LX + 44, LY + 4, "data flow", size=11, fill=MUTED, anchor="start")
arrow([(LX + 120, LY), (LX + 156, LY)], dashed=True, color=BAD)
text(LX + 164, LY + 4, "rejected rows", size=11, fill=MUTED, anchor="start")
arrow([(LX, LY + 22), (LX + 36, LY + 22)], dotted=True)
text(LX + 44, LY + 26, "hand-off (export, not a live connection)", size=11, fill=MUTED, anchor="start")
text(
    WIDTH - 24,
    HEIGHT - 16,
    "All data is invented. Names match the code.",
    size=11,
    fill=MUTED,
    anchor="end",
    italic=True,
)

add("</svg>")
OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote {OUT.relative_to(HERE.parent.parent)}")
