"""Publish the basin example's center histories and peak ratios.

The nine cases take minutes each, so this script reduces finished runs
instead of running the example. Run the example, then:

    python scripts/basin_plots.py example_outputs/basin/responses

It reads the probe histories that ``generate_results`` writes and saves
``center.json`` and ``peaks.json`` for the example's page.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "website/docs/assets/examples/basin"
SITES = (1, 2, 3)
# Series order sets each curve's color and dash: the basins come first.
CASES = ("elastic", "plastic", "no_basin")
LABELS = {"elastic": "Elastic basin", "plastic": "Plastic basin", "no_basin": "No basin"}
PROBES = ("center", "edge", "outside")
# The outside probe lies on the DRM layer, so the page shows no ratios there.
BAR_PROBES = ("center", "edge")
COMPONENTS = "XYZ"
# The histories show the strong shaking; the peak ratios use the whole record.
SHOWN_UNTIL = 20.0


def read_histories(folder):
    """Read every probe history and keep the interval all cases share.

    Args:
        folder: The example's responses folder.

    Returns:
        Arrays of time, three accelerations and three displacements,
        keyed by site, case and probe.

    Raises:
        ValueError: If a history is malformed or the cases share no interval.
    """
    histories = {}
    for site in SITES:
        for case in CASES:
            for probe in PROBES:
                path = folder / f"site{site}_{case}_{probe}.csv"
                values = np.loadtxt(path, delimiter=",", skiprows=1, ndmin=2)
                if values.shape[1] != 7 or len(values) < 2 or not np.isfinite(values).all():
                    raise ValueError(f"Invalid probe history: {path}")
                if np.any(np.diff(values[:, 0]) <= 0):
                    raise ValueError(f"Non-increasing probe timestamps: {path}")
                histories[site, case, probe] = values
    start = max(values[0, 0] for values in histories.values())
    end = min(values[-1, 0] for values in histories.values())
    if end <= start:
        raise ValueError("Probe histories have no shared comparison interval")
    return {key: values[(values[:, 0] >= start) & (values[:, 0] <= end)]
            for key, values in histories.items()}


def symmetric_ticks(peak):
    """Choose round ticks, at most three on each side of zero, that cover a peak.

    Args:
        peak: Largest absolute value to show.

    Returns:
        Increasing tick values, symmetric about zero.
    """
    unit = 10 ** math.floor(math.log10(peak / 3))
    step = next(unit * n for n in (1, 2, 2.5, 5, 10) if 3 * unit * n >= peak)
    count = math.ceil(peak / step)
    ticks = [round(step * k, 10) for k in range(-count, count + 1)]
    return [int(tick) if float(tick).is_integer() else tick for tick in ticks]


def center_plot(histories, site, column):
    """Overlay one site's center acceleration component for the three cases.

    Args:
        histories: Probe histories from ``read_histories``.
        site: SW4 site number.
        column: Component index, 0 for X, 1 for Y and 2 for Z.

    Returns:
        A line plot of the first 20 s for the shared documentation viewer.
        The page shows one basin with the background, so both tabs share the
        plot's range.
    """
    series = []
    for case in CASES:
        values = histories[site, case, "center"]
        values = values[values[:, 0] <= SHOWN_UNTIL]
        points = [[round(float(t), 2), round(float(a), 3)]
                  for t, a in zip(values[:, 0], values[:, column + 1], strict=True)]
        series.append({"label": LABELS[case], "kind": "line", "points": points})
    peak = max(abs(point[1]) for item in series for point in item["points"])
    return {
        "x": "Time (s)", "y": f"Site {site}, {COMPONENTS[column]} (m/s²)",
        "xTicks": list(range(0, int(SHOWN_UNTIL) + 1, 5)), "yTicks": symmetric_ticks(peak),
        "series": series,
    }


def peak_ratios(histories, probe, column):
    """Compute each basin's peak over the no-basin peak at one probe.

    Args:
        histories: Probe histories from ``read_histories``.
        probe: ``"center"`` or ``"edge"``.
        column: Component index, 0 for X, 1 for Y and 2 for Z.

    Returns:
        Ratios keyed by case, one per site.

    Raises:
        ValueError: If a no-basin peak is zero.
    """
    ratios = {}
    for case in ("elastic", "plastic"):
        ratios[case] = []
        for site in SITES:
            baseline = np.abs(histories[site, "no_basin", probe][:, column + 1]).max()
            if baseline == 0:
                raise ValueError(f"Zero no-basin peak at site {site}, {probe}, {COMPONENTS[column]}")
            ratios[case].append(float(np.abs(histories[site, case, probe][:, column + 1]).max() / baseline))
    return ratios


def main():
    """Reduce the nine cases and write, or check, the page's plot data."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("responses", type=Path, nargs="?", default=Path("example_outputs/basin/responses"),
                        help="Folder holding the example's probe CSVs")
    parser.add_argument("--check", action="store_true", help="Fail if the published data is stale")
    args = parser.parse_args()

    histories = read_histories(args.responses)
    center = {f"site{site}_{component.lower()}": center_plot(histories, site, column)
              for site in SITES for column, component in enumerate(COMPONENTS)}

    ratios = {(probe, column): peak_ratios(histories, probe, column)
              for probe in BAR_PROBES for column in range(3)}
    largest = max(value for pair in ratios.values() for values in pair.values() for value in values)
    # Every bar plot shares one range, from zero to the next whole ratio.
    ratio_ticks = list(range(math.ceil(largest) + 1))
    peaks = {}
    for (probe, column), pair in ratios.items():
        peaks[f"{probe}_{COMPONENTS[column].lower()}"] = {
            "x": "Site", "y": f"{COMPONENTS[column]} peak ratio",
            "xTicks": list(SITES), "yTicks": ratio_ticks, "yReference": 1,
            "series": [{"label": LABELS[case], "kind": "bar",
                        "points": [[site, round(value, 3)] for site, value in zip(SITES, pair[case], strict=True)]}
                       for case in ("elastic", "plastic")],
        }

    print("probe    site  elastic X / Y / Z     plastic X / Y / Z")
    for probe in BAR_PROBES:
        for index, site in enumerate(SITES):
            row = [" / ".join(f"{ratios[probe, column][case][index]:.2f}" for column in range(3))
                   for case in ("elastic", "plastic")]
            print(f"{probe:8s} {site:4d}  {row[0]:20s}  {row[1]}")

    for filename, plots in {"center.json": center, "peaks.json": peaks}.items():
        destination = ASSETS / filename
        data = json.dumps(plots, allow_nan=False, separators=(",", ":"), ensure_ascii=False) + "\n"
        if args.check:
            if not destination.exists() or destination.read_text(encoding="utf-8") != data:
                raise SystemExit(f"Stale plot data in {filename}. Run the generator without --check")
        else:
            destination.write_text(data, encoding="utf-8")
        print(f"{'Checked' if args.check else 'Updated'} {filename}")


if __name__ == "__main__":
    main()
