"""Publish the Ricker column histories and deformed mesh from local runs."""

import json
import os
from pathlib import Path
import subprocess

import femora as fm
import numpy as np

from _publish_plots import publish

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/site_response/deconvolved_ricker_site_response.py"
ASSETS = ROOT / "website/docs/assets/examples"
DATA = ASSETS / "deconvolved-ricker-site-response/results.json"


def plot_data(case):
    """Compare surface histories and extract the motion of each laminar level.

    Args:
        case: Completed site response example.

    Returns:
        Time and frequency plots plus the horizontal displacement of the column.
    """
    case["model"].export_to_tcl("ricker.tcl")
    subprocess.run([os.environ["FEMORA_OPENSEES"], "ricker.tcl"], check=True)
    time = case["time"]
    base, target, surface = case["base_g"], case["target_g"], case["surface_g"]
    np.testing.assert_allclose(time, np.arange(1, 5001) * case["dt"], atol=1e-10)
    assert case["relative_rms"] < 0.05
    with fm.results.open("column0.vtkhdf") as other:
        np.testing.assert_allclose(other.times, time, atol=1e-10)
        top = other.nearest_point((0, 0, 0), tolerance=1e-6)
        opensees = np.asarray(other.point_history("acceleration", top, component="x")) / case["g"] + base
    np.testing.assert_allclose(opensees, surface, atol=1e-8, rtol=0)
    print("Maximum solver difference (g)", np.max(np.abs(opensees - surface)))
    print("Peak times (s)", time[np.argmax(abs(base))], time[np.argmax(abs(surface))])

    def line(label, x, y):
        return dict(label=label, kind="line", points=np.column_stack((x, y)).round(7).tolist())

    # Show the pulse at full resolution on the common deconvolution clock.
    window = (time >= 1.7) & (time <= 2.35)

    def history(**motions):
        return dict(x="Time (s)", y="Acceleration (g)",
                    series=[line(label, time[window], values[window]) for label, values in motions.items()])

    # Sample the two finite records on the same 0.01 Hz grid without extending the run.
    nfft = round(1 / (case["dt"] * 0.01))
    freq = np.fft.rfftfreq(nfft, case["dt"])
    amplitude = np.abs(np.fft.rfft(base, n=nfft))
    band = (freq > 0) & (freq <= 30) & (amplitude > 0.001 * amplitude.max())
    f = freq[band]
    numerical = np.abs(np.fft.rfft(surface, n=nfft))[band] / amplitude[band]
    _, analytical, _ = case["transfer"].compute(frequency=f)
    target_freq = np.fft.rfftfreq(len(time), case["dt"])
    spectrum = np.abs(np.fft.rfft(target))
    keep = target_freq <= 50
    print("Amplification peak (Hz)", f[numerical.argmax()], f[np.abs(analytical).argmax()])

    mesh = json.loads((ASSETS / "soil-column/mesh.json").read_text())
    with case["results"].open() as response:
        points = response.mesh().points
        nodes = np.flatnonzero((points[:, 0] == 0) & (points[:, 1] == 0))
        nodes = nodes[np.argsort(points[nodes, 2])]
        np.testing.assert_allclose(points[nodes, 2], mesh["z"], atol=1e-6)
        frames = np.flatnonzero(window)[::2]
        motion = np.array([
            np.concatenate(list(response.iter_blocks("displacement", step=int(i))))[nodes, 0]
            for i in frames
        ])
        np.testing.assert_allclose(motion[:, 0], 0, atol=1e-10)
        print("Peak relative displacement (mm)", np.max(abs(motion)) * 1000)
    return {
        "input": history(Target=target, Base=base),
        "response": history(Femora=surface, Target=target),
        "comparison": history(Femora=surface, OpenSees=opensees),
        "difference": dict(x="Time (s)", y="Difference (10⁻¹⁰ g)",
                           series=[line("Femora − OpenSees", time[window],
                                        (surface[window] - opensees[window]) * 1e10)]),
        "spectrum": dict(x="Frequency (Hz)", y="Normalized amplitude",
                         series=[line("Target", target_freq[keep], spectrum[keep] / spectrum.max())]),
        "transfer": dict(x="Frequency (Hz)", y="Amplification",
                         series=[line("Femora", f, numerical), line("Analytical", f, abs(analytical))]),
        "wave": dict(time=time[frames].round(4).tolist(), dx=motion.round(8).tolist()),
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data, extra_files={"wave.json": ["wave"]})
