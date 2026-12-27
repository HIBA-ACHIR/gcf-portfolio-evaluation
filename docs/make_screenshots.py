"""Render the real output of the project's commands as terminal-style images.

Run from the repository root: python docs/make_screenshots.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

OUT = Path("docs/images")
SHOTS = {
    "search.png": (
        'gcfeval search "solar irrigation" -k 6',
        ["-m", "gcfeval.cli", "search", "solar irrigation", "-k", "6"],
    ),
    "tests.png": ("pytest -v", ["-m", "pytest", "-v", "--no-header", "-p", "no:cacheprovider"]),
}


def render(command: str, output: str, path: Path) -> None:
    lines = [f"$ {command}", *output.rstrip().splitlines()]
    width = max(len(line) for line in lines)
    size = (width * 0.085 + 0.5, len(lines) * 0.21 + 0.5)
    figure = plt.figure(figsize=size, facecolor="#1a1a19")
    figure.text(
        0.25 / size[0],
        1 - 0.25 / size[1],
        "\n".join(lines),
        va="top",
        family="DejaVu Sans Mono",
        fontsize=10,
        color="#f0efec",
        linespacing=1.35,
        parse_math=False,
    )
    figure.savefig(path, dpi=130, facecolor=figure.get_facecolor())
    plt.close(figure)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (command, arguments) in SHOTS.items():
        result = subprocess.run(
            [sys.executable, *arguments],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "COLUMNS": "90"},
            check=True,
        )
        render(command, result.stdout, OUT / name)


if __name__ == "__main__":
    main()
