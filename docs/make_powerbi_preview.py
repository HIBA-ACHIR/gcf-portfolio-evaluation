"""Draw a preview of the Power BI overview page from the layout and the real data.

This is NOT a Power BI screenshot; the image says so.
Run from the repository root: python docs/make_powerbi_preview.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from gcfeval import analysis, clean, powerbi

WIDTH, HEIGHT = 1280, 750
BLUE, INK, MUTED, CARD = "#2a78d6", "#0b0b0b", "#52514e", "#fcfcfb"


def main() -> None:
    tables = clean.build_tables(clean.load_raw(Path("data/raw")))
    projects = tables["projects"]
    usd = projects["financing_usd"]
    direct = usd[projects["direct_access"].astype(bool)].sum() / usd.sum()
    cards = {
        "Allocated Funding": f"${usd.sum() / 1e9:.2f}bn",
        "Projects": str(len(projects)),
        "Median Project Size": f"${usd.median() / 1e6:.1f}m",
        "Direct Access Share": f"{direct:.1%}",
    }
    series = {
        "Funding by region": analysis.by_region(tables)["financing_usd"] / 1e9,
        "Funding by theme": projects.groupby("theme")["financing_usd"].sum() / 1e9,
        "Approvals by year": projects.groupby("approval_year").size(),
    }

    figure = plt.figure(figsize=(WIDTH / 100, HEIGHT / 100), facecolor="#f4f3ee")
    canvas = figure.add_axes((0, 0, 1, 1))
    canvas.set_xlim(0, WIDTH)
    canvas.set_ylim(HEIGHT, 0)
    canvas.axis("off")

    for kind, title, (x, y, width, height), roles in powerbi.PAGES["overview"][1]:
        canvas.add_patch(Rectangle((x, y), width, height, facecolor=CARD, edgecolor="#dddcd4"))
        canvas.text(x + 12, y + 22, title, color=MUTED, fontsize=9)
        if kind == "slicer":
            canvas.text(x + 12, y + 55, "All  ▾", color=INK, fontsize=10)
        elif kind == "card":
            canvas.text(x + 12, y + 85, cards[roles["Values"]], color=INK, fontsize=22)
        else:
            values = series[title]
            vertical = kind == "clusteredColumnChart"
            left = x + (30 if vertical else 290)
            box = (left, y + 45, width - (left - x) - 30, height - 70)
            axis = figure.add_axes(
                (box[0] / WIDTH, 1 - (box[1] + box[3]) / HEIGHT, box[2] / WIDTH, box[3] / HEIGHT)
            )
            axis.set_facecolor(CARD)
            if vertical:
                bars = axis.bar([str(int(i)) for i in values.index], values, color=BLUE, width=0.6)
                axis.bar_label(bars, fontsize=8, padding=2)
                axis.set_yticks([])
            else:
                values = values.sort_values()
                bars = axis.barh(values.index, values, color=BLUE, height=0.6)
                axis.bar_label(bars, fmt="%.1f", fontsize=8, padding=3)
                axis.set_xticks([])
            axis.tick_params(length=0, labelsize=8, labelcolor=MUTED)
            for spine in axis.spines.values():
                spine.set_visible(False)

    canvas.text(
        WIDTH / 2,
        732,
        "Layout preview drawn in Python from the project data. Not a Power BI screenshot.",
        ha="center",
        color=MUTED,
        fontsize=10,
    )
    figure.savefig("docs/images/powerbi_preview.png", dpi=100)
    plt.close(figure)


if __name__ == "__main__":
    main()
