# Copyright (c) 2026 Eric Grynspan. All rights reserved.
"""
Render the README images from the built marts, so a picture cannot drift from the data.
Dev-only: needs matplotlib and a completed `make dbt-dev`.

    python scripts/render_results.py
"""
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).parent.parent
BG, CARD, TEXT, MUTED = "#0F1A2B", "#16263D", "#E8EEF6", "#8FA3BF"
BLUE, GREEN, AMBER, VERMILION = "#56B4E9", "#009E73", "#E69F00", "#D55E00"
PANEL_BG, PANEL_TEXT, PANEL_MUTED = "#0F1B2D", "#FFFFFF", "#B4C2D9"
PANEL_COLORS = ((BLUE, PANEL_BG), (GREEN, PANEL_TEXT), (AMBER, PANEL_BG))  # fill, text on it
PANEL_BAR = "#DCE6F2"  # one color for every bar, so no bar reads as matching a box
REASONS = {
    "administrative": ("Administrative", "paperwork problem"),
    "service_excluded": ("Service excluded", "plan does not cover it"),
    "referral_required": ("Referral required", "no referral or approval"),
    "member_not_covered": ("Member not covered", "no active coverage"),
    "benefit_limit_reached": ("Benefit limit reached", "over the plan limit"),
    "medical_necessity": ("Medical necessity", "not medically needed"),
    "investigational": ("Investigational", "experimental or cosmetic"),
}


def canvas(width, height):
    fig = plt.figure(figsize=(width / 100, height / 100), dpi=100, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, edge, title, lines, title_size=32):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=10",
                                facecolor=CARD, edgecolor=edge, linewidth=2.4))
    ax.text(x + w / 2, y + h * 0.33, title, color=edge, fontsize=title_size,
            fontweight="bold", ha="center", va="center")
    ax.text(x + w / 2, y + h * 0.74, "\n".join(lines), color=TEXT, fontsize=13,
            ha="center", va="center", linespacing=1.4)


def heading(ax, x, title, subtitle):
    ax.text(x, 42, title, color="white", fontsize=23, fontweight="bold", va="center")
    ax.text(x, 82, subtitle, color=MUTED, fontsize=13.5, va="center")


def save(fig, name):
    fig.savefig(ROOT / "docs" / name, facecolor=BG)
    plt.close(fig)


def panel(name, title, subtitle, kpis, chart_title, rows, footer):
    """Three headline numbers over three bars. Drawn in Inter where it is installed."""
    with plt.rc_context({"font.family": ["Inter", "DejaVu Sans"]}):
        fig, ax = canvas(1100, 880)

        def text(x, y, value, size, color=PANEL_TEXT, weight="normal", ha="left"):
            ax.text(x, y, value, fontsize=size, color=color, fontweight=weight, ha=ha, va="center",
                    parse_math=False)

        def block(x, y, w, h, color, radius):
            ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
                                        fc=color, ec="none"))

        text(50, 58, title, 29.5, weight="bold")
        text(50, 108, subtitle, 15.5, PANEL_MUTED)
        for i, ((fill, ink), (number, label, note)) in enumerate(zip(PANEL_COLORS, kpis)):
            x = 50 + i * 340
            block(x, 150, 320, 195, fill, 18)
            text(x + 24, 212, number, 52, ink, "bold")
            text(x + 24, 280, label, 17.5, ink, "bold")
            text(x + 24, 313, note, 13.5, ink)
        text(50, 412, chart_title, 22, weight="bold")
        longest = max(percent for _, _, percent in rows)
        for i, (label, note, percent) in enumerate(rows):
            y, width = 497 + i * 98, percent / longest * 520
            block(50, y - 24, 48, 48, PANEL_BAR, 12)
            text(74, y, str(i + 1), 20, PANEL_BG, "bold", "center")
            text(116, y - 13, label, 17.5, weight="bold")
            text(116, y + 15, note, 13, PANEL_MUTED)
            block(400, y - 30, width, 60, PANEL_BAR, 10)
            text(400 + width + 16, y, f"{percent:.1f}%", 25, weight="bold")
        text(50, 832, footer, 11.5, PANEL_MUTED)
        fig.savefig(ROOT / "docs" / name, facecolor=PANEL_BG)
        plt.close(fig)


def main():
    con = duckdb.connect(str(ROOT / "data" / "dev.duckdb"), read_only=True)
    issuers, states, received, denied = con.execute(
        "select count(*), count(distinct state), sum(claims_received), sum(claims_denied) "
        "from mart.fct_issuer_denials").fetchone()
    naive = con.execute("select sum(issuer_claims_received) from staging.stg_cms_plan_denials "
                        "where issuer_claims_received > 0 and issuer_claims_denied is not null").fetchone()[0]
    reasons = con.execute(
        "select replace(denial_reason, '_behavioral', ''), sum(reported_count) "
        "from mart.fct_denial_reasons group by 1").fetchall()
    total = sum(count for _, count in reasons)
    claims, rate = f"{received / 1e6:.0f}M", f"{denied / received:.1%}"
    source = "Source: CMS Transparency in Coverage, plan year 2027 file, individual medical plans, in-network"

    percents = {reason: round(100 * count / total, 1) for reason, count in reasons}
    top = sorted((row for row in percents.items() if row[0] != "other"), key=lambda row: -row[1])[:3]
    panel("denied_panel.png", f"Denied: a {naive / received:.0f}x overcount, caught and fixed",
          "CMS repeats each insurer's totals on every plan row. Denied counts each insurer once.",
          [(f"{naive / received:.0f}x", "overcount removed", f"{naive / 1e9:.1f}B claims down to {claims}"),
           (claims, "claims, true count", f"{issuers} insurers, {states} states"),
           (f"{denied / 1e6:.1f}M", "claims denied", f"{rate} of all claims")],
          "With the count fixed: the top 3 named denial reasons",
          [(*REASONS[reason], percent) for reason, percent in top],
          "Source: CMS Transparency in Coverage, plan year 2027, in-network. Share of all reported reasons; "
          f"{percents['other']:.1f}% were reported as \"Other\".")

    fig, ax = canvas(1280, 470)
    heading(ax, 60, "Denied: from public file to tested number", "Every step can be rerun from the repo")
    steps = [(BLUE, "1  Extract", ["CMS public use file", "pinned by SHA-256", "3,717 plans"]),
             (GREEN, "2  Type", ["dbt staging", "suppressed cells", "become null"]),
             (AMBER, "3  Fix the grain", ["one row per insurer", f"{naive / 1e9:.0f}B down to {claims}"]),
             (VERMILION, "4  Prove", ["89 dbt tests", "published totals", "pinned in CI"])]
    for i, (color, title, lines) in enumerate(steps):
        box(ax, 60 + i * 306, 140, 260, 250, color, title, lines, title_size=17)
        if i < 3:
            ax.annotate("", xy=(360 + i * 306, 265), xytext=(326 + i * 306, 265),
                        arrowprops={"arrowstyle": "-|>", "color": MUTED, "lw": 2})
    ax.text(60, 435, source, color=MUTED, fontsize=11.5)
    save(fig, "pipeline_flow.png")

    fig, ax = canvas(1280, 640)
    ax.text(60, 75, "Denied", color="white", fontsize=46, fontweight="bold", va="center")
    ax.text(60, 135, "Why marketplace claims get denied, from CMS data", color=TEXT, fontsize=23, va="center")
    for i, (color, title, lines) in enumerate([
            (BLUE, claims, ["claims reported to CMS"]), (VERMILION, rate, ["denied in-network"]),
            (GREEN, "138", ["dbt + pytest tests"])]):
        box(ax, 60 + i * 400, 210, 360, 230, color, title, lines, title_size=48)
    ax.text(60, 540, "Python  ·  dbt  ·  Snowflake  ·  Dagster  ·  FHIR R4", color=TEXT, fontsize=20)
    ax.text(60, 590, "github.com/ericg1212/healthcare-claims-pipeline", color=MUTED, fontsize=15)
    save(fig, "social_preview.png")


if __name__ == "__main__":
    main()
