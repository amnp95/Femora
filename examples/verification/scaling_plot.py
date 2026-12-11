"""Draw the many-node figure of the *Performance and Scaling* page and print its table.

The measurements are the CSV beside the page's figures
(``website/docs/assets/verification/performance-vista-scaling.csv``), which FemoraX's
``benchmarks/scaling/collect.py`` makes from the outputs of the Vista scaling jobs: one row
per run of the fully plastic sand box, with the partition (``gh``: one H200 a node; ``gg``:
144 Grace cores a node), the number of nodes, the element type, the number of elements, the
shaking's steps and the time of a step. This script only draws and tabulates them; the runs
themselves are described on the page.

Three kinds of run are told apart by their size:

- weak scaling: ``SSPbrick`` boxes whose size grows with the number of nodes (the same
  elements per node);
- strong scaling: the ``SSPbrick`` box of about 500 million elements on several node counts;
- ``stdBrick``: the largest box one job allows, one run per partition.

Run from the repository root::

    python examples/verification/scaling_plot.py

or name the CSV and the figure::

    python examples/verification/scaling_plot.py --csv runs.csv --figure scaling.png
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, NullFormatter  # noqa: E402

ASSETS = Path("website/docs/assets/verification")
# An SSPbrick box at least this large is the strong-scaling box (about 500 million elements); the weak series end at
# 320 million (32 gh nodes) and 400 million (16 gg nodes).
STRONG_ELEMENTS = 4.5e8
STYLE = {
    "gh": dict(color="#b65f3a", marker="o", linestyle="-", label="gh nodes, one H200 each"),
    "gg": dict(color="#315c6d", marker="s", linestyle=(0, (4, 2)), label="gg nodes, 144 Grace cores each"),
}


def read_runs(path: Path) -> list:
    """Return the runs of the CSV as dictionaries with numbers where the columns hold numbers."""
    runs = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            row["nodes"] = int(row["nodes"])
            row["elements"] = int(row["elements"])
            row["shaking_steps"] = int(row["shaking_steps"])
            row["shaking_ms_per_step"] = float(row["shaking_ms_per_step"])
            runs.append(row)
    return runs


def kind(run: dict) -> str:
    """Return ``"weak"``, ``"strong"`` or ``"stdBrick"`` for a run (see the module's description)."""
    if run["element"] != "SSPbrick":
        return "stdBrick"
    return "strong" if run["elements"] >= STRONG_ELEMENTS else "weak"


def node_hours_per_second(run: dict) -> float:
    """Return the node-hours one second of shaking costs: nodes x steps x time of a step.

    The jobs shake the box for one second, so the run's shaking steps are the steps of one
    simulated second.
    """
    return run["nodes"] * run["shaking_steps"] * run["shaking_ms_per_step"] / 1000.0 / 3600.0


def table(runs: list) -> str:
    """Return the page's table in Markdown: each run, its efficiency and its node-hours.

    Weak scaling's efficiency is the one-node time of a step over this run's; strong
    scaling's speed-up is relative to the run on the fewest nodes of the same partition.
    """
    lines = [
        "| Run | Partition | Nodes | Elements | Shaking step (ms) | Efficiency or speed-up | Node-hours per simulated second |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for name in ("weak", "strong", "stdBrick"):
        for partition in ("gh", "gg"):
            group = sorted((r for r in runs if kind(r) == name and r["partition"] == partition), key=lambda r: r["nodes"])
            if not group:
                continue
            first = group[0]
            for run in group:
                if name == "weak":
                    ratio = f"{first['shaking_ms_per_step'] / run['shaking_ms_per_step']:.2f}"
                elif name == "strong" and run is first:
                    ratio = "the base"
                elif name == "strong":
                    ratio = f"{first['shaking_ms_per_step'] / run['shaking_ms_per_step']:.2f} for {run['nodes'] / first['nodes']:.2f} x the nodes"
                else:
                    ratio = ""
                lines.append(
                    f"| {name} | {partition} | {run['nodes']} | {run['elements']:,} | {run['shaking_ms_per_step']:,.1f} "
                    f"| {ratio} | {node_hours_per_second(run):.2f} |"
                )
    return "\n".join(lines)


def draw(runs: list, figure_path: Path) -> None:
    """Draw weak scaling (left) and strong scaling (right): the time of a step against the nodes."""
    figure, (weak, strong) = plt.subplots(1, 2, figsize=(10.0, 4.2))
    for partition, style in STYLE.items():
        for axis, name in ((weak, "weak"), (strong, "strong")):
            group = sorted((r for r in runs if kind(r) == name and r["partition"] == partition), key=lambda r: r["nodes"])
            if not group:
                continue
            x = [r["nodes"] for r in group]
            y = [r["shaking_ms_per_step"] for r in group]
            axis.plot(x, y, linewidth=1.6, markersize=6, markeredgewidth=1.3, **style)
            # The ideal: the same time on every node count (weak), the time falling as 1 / nodes (strong).
            ideal = [y[0]] * len(x) if name == "weak" else [y[0] * x[0] / n for n in x]
            axis.plot(x, ideal, color=style["color"], linewidth=0.8, linestyle=":")
    weak.set_title("Weak scaling: the same elements per node", fontsize=10)
    strong.set_title("Strong scaling: about 500 million elements", fontsize=10)
    plain = FuncFormatter(lambda value, _: f"{value:,.0f}")
    for axis, name in ((weak, "weak"), (strong, "strong")):
        axis.set_xscale("log", base=2)
        axis.set_xticks(sorted({r["nodes"] for r in runs if kind(r) == name}))
        axis.xaxis.set_major_formatter(plain)
        axis.xaxis.set_minor_formatter(NullFormatter())
        if name == "strong":
            # Times falling as 1 / nodes: a log axis shows the ideal as a straight line.
            axis.set_yscale("log")
            axis.yaxis.set_minor_formatter(plain)
            axis.tick_params(axis="y", which="minor", labelsize=8)
        else:
            # Times that should stay flat: a linear axis from zero shows the departures at their true size.
            top = max((r["shaking_ms_per_step"] for r in runs if kind(r) == "weak"), default=1.0)
            axis.set_ylim(0.0, 1.25 * top)
        axis.yaxis.set_major_formatter(plain)  # after the scale, which resets the formatters
        axis.set_xlabel("Nodes")
        axis.grid(True, which="major", color="#dddddd", linewidth=0.6)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
    weak.set_ylabel("Time of a shaking step (ms)")
    weak.plot([], [], color="#777777", linewidth=0.8, linestyle=":", label="ideal")
    weak.legend(frameon=False, fontsize=9)
    figure.tight_layout()
    figure.savefig(figure_path, dpi=160)


def main() -> None:
    """Read the runs, draw the figure and print the table."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, default=ASSETS / "performance-vista-scaling.csv")
    parser.add_argument("--figure", type=Path, default=ASSETS / "performance-vista-scaling.png")
    args = parser.parse_args()
    runs = read_runs(args.csv)
    draw(runs, args.figure)
    print(table(runs))


if __name__ == "__main__":
    main()
