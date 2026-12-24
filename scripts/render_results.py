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


def main():
    con = duckdb.connect(str(ROOT / "data" / "dev.duckdb"), read_only=True)
    issuers, states, received, denied = con.execute(
        "select count(*), count(distinct state), sum(claims_received), sum(claims_denied) "
        "from mart.fct_issuer_denials").fetchone()
    naive = con.execute("select sum(issuer_claims_received) from staging.stg_cms_plan_denials "
                        "where issuer_claims_received > 0 and issuer_claims_denied is not null").fetchone()[0]
    reasons = con.execute(
        "select replace(denial_reason, '_behavioral', ''), sum(reported_count) "
        "from mart.fct_denial_reasons group by 1 order by 2").fetchall()
    reasons.sort(key=lambda row: row[0] != "other")  # drawn in reverse, so the catch-all lands last
    total = sum(count for _, count in reasons)
    claims, rate = f"{received / 1e6:.0f}M", f"{denied / received:.1%}"
    source = "Source: CMS Transparency in Coverage, plan year 2027 file, individual medical plans, in-network"

    fig, ax = canvas(1100, 440)
    heading(ax, 44, f"Denied: insurers deny {rate} of marketplace claims",
            f"{issuers} insurers, {states} states, from the counts they report to CMS")
    cards = [(BLUE, claims, ["claims reported", "at the correct grain"]),
             (VERMILION, f"{denied / 1e6:.1f}M", ["claims denied", "in-network"]),
             (GREEN, f"{naive / received:.0f}x", ["overcount avoided by", "one row per insurer"]),
             (AMBER, "138", ["dbt + pytest tests,", "published totals pinned"])]
    for i, (color, title, lines) in enumerate(cards):
        box(ax, 44 + i * 256, 125, 236, 190, color, title, lines)
    ax.text(44, 385, source, color=MUTED, fontsize=11.5)
    save(fig, "denied_results.png")

    shares = {reason: count / total for reason, count in reasons}
    labels = {"administrative": ("Administrative", "paperwork problem"),
              "service_excluded": ("Service excluded", "plan does not cover it"),
              "referral_required": ("Referral required", "no referral or approval"),
              "member_not_covered": ("Member not covered", "no active coverage"),
              "benefit_limit_reached": ("Benefit limit reached", "over the plan limit"),
              "medical_necessity": ("Medical necessity", "not medically needed"),
              "investigational": ("Investigational", "experimental or cosmetic")}
    top = sorted((row for row in shares.items() if row[0] != "other"), key=lambda row: -row[1])[:3]
    fig, ax = canvas(1100, 440)
    heading(ax, 44, "Top 3 reasons claims get denied",
            "Share of all reasons insurers reported to CMS, in-network")
    for i, (color, (reason, share)) in enumerate(zip((BLUE, GREEN, AMBER), top)):
        y, (name, note) = 155 + i * 80, labels[reason]
        ax.text(290, y - 11, name, color=TEXT, fontsize=17, fontweight="bold", ha="right", va="center")
        ax.text(290, y + 14, note, color=MUTED, fontsize=12, ha="right", va="center")
        ax.barh(y, share / top[0][1] * 640, left=310, height=48, color=color)
        ax.text(324 + share / top[0][1] * 640, y, f"{share:.1%}", color=TEXT, fontsize=20,
                fontweight="bold", va="center")
    ax.text(44, 400, f"Named reasons only; {shares['other']:.1%} were reported as \"Other\". "
            "Source: CMS Transparency in Coverage, plan year 2027.", color=MUTED, fontsize=11)
    save(fig, "denied_funnel.png")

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
