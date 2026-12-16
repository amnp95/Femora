"""Publish the surface response and amplification of the 3D soil domain."""

from pathlib import Path
import runpy

import numpy as np

from _publish_plots import publish

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/site_response/partitioned_layered_soil_domain.py"
DATA = ROOT / "website/docs/assets/examples/partitioned-layered-soil-domain/results.json"


def plot_data(case):
    """Compare the computed response with the layered column solution.

    Args:
        case: Globals from the completed soil domain example.

    Returns:
        Surface histories near peak motion and the full amplification curve.
    """
    time = case["time"]
    center = case["acceleration"]
    corner = case["corner_acceleration"]
    # The recorder samples on solver steps. Check the actual grid used by the FFT.
    dt = np.diff(time)
    np.testing.assert_allclose(dt, dt.mean(), atol=1e-8, rtol=0)
    if not (0 < time[0] <= 0.01 and 0.01 - 1e-8 <= dt.mean() < 0.02
            and time[-1] <= case["DYNAMIC_FINAL_TIME"] <= time[-1] + dt.mean() + 1e-8):
        raise ValueError("Expected a full sweep sampled at the requested recorder interval")
    if not np.isfinite([center, corner]).all() or not np.isfinite(case["amplification"]).all():
        raise ValueError("Expected finite histories and amplification")
    near_peak = np.abs(time - time[np.argmax(abs(center))]) <= 0.75
    column = runpy.run_path(str(ROOT / "examples/verification/layered_elastic_soil_column.py"))
    damping = dict(f1=2.76, f2=13.84, damping_factor=0.03)
    frequency, analytical = column["analytical_transfer_function"](case["LAYERS"], damping, case["GRAVITY"])

    def line(label, x, y):
        points = np.column_stack((x, y)).round(6).tolist()
        return dict(label=label, kind="line", points=points)

    return {
        "surface": dict(x="Time (s)", y="Acceleration (m/s²)", series=[
            line("Center", time[near_peak], center[near_peak]),
            line("Corner", time[near_peak], corner[near_peak]),
        ]),
        "transfer": dict(x="Frequency (Hz)", y="Amplification", series=[
            line("Femora", case["frequency"], case["amplification"]),
            line("Analytical", frequency, analytical),
        ]),
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data)
