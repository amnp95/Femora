"""Draw the figure of the *Performance and Scaling* page from its measurements.

The measurements are the CSV beside the page's figures
(``website/docs/assets/verification/performance-lonestar6.csv``): one row per run of the
fully plastic sand box, with the program, the hardware, the number of elements, the time of
the gravity stage, the time of a step of the shaking and the whole run's time. This script
only draws them; the runs themselves are described on the page.

Run from the repository root::

    python examples/verification/performance_plot.py
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ASSETS = Path("website/docs/assets/verification")
SERIES = {
    "OpenSees, one EPYC core": dict(color="#315c6d", marker="s", linestyle="-"),
    "FemoraX, 128 EPYC cores": dict(color="#b65f3a", marker="o", linestyle=(0, (4, 2)), markerfacecolor="none"),
    "FemoraX, one A100": dict(color="#b65f3a", marker="o", linestyle="-"),
}


def read_runs(path: Path) -> dict:
    """Return the runs of the CSV, grouped by series: (elements, milliseconds per step)."""
    runs: dict = {name: [] for name in SERIES}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            runs[row["series"]].append((int(row["elements"]), float(row["shaking_ms_per_step"])))
    return {name: sorted(points) for name, points in runs.items() if points}


def main() -> None:
    """Draw the time of a shaking step against the model size, one line per program and hardware."""
    runs = read_runs(ASSETS / "performance-lonestar6.csv")
    figure, axis = plt.subplots(figsize=(7.0, 4.4))
    for name, points in runs.items():
        x = [p[0] for p in points]
        y = [p[1] for p in points]
        axis.plot(x, y, linewidth=1.6, markersize=6, markeredgewidth=1.3, **SERIES[name])
        axis.annotate(name, (x[-1], y[-1]), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9,
                      color="#333333")
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel("Elements")
    axis.set_ylabel("Time of a shaking step (ms)")
    axis.set_xlim(5e3, 1.2e8)
    axis.grid(True, which="major", color="#dddddd", linewidth=0.6)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    figure.tight_layout()
    figure.savefig(ASSETS / "performance-lonestar6.png", dpi=160)


if __name__ == "__main__":
    main()
