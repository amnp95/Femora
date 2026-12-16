# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Plot and animate the layered elastic soil-column response."""

from __future__ import annotations

import argparse
from pathlib import Path

import femora as fm
import matplotlib.pyplot as plt
import numpy as np

from femora.tools.transferFunction import TransferFunction
from femora.utils.paths import motions_dir


OUTPUT_DIR = Path("example_outputs") / "layered_elastic_soil_column"
RESULTS_DIR = OUTPUT_DIR / "results"
POSTPROCESS_DIR = OUTPUT_DIR / "post_processing"

GRAVITY = 9.81
SURFACE_COORDINATE = np.array([0.0, 0.0, 0.0])
MAX_FREQUENCY = 22.0
DEFORMATION_SCALE = 15.0
MOVIE_STRIDE = 2
MOVIE_FRAME_RATE = 50


def compute_numerical_transfer_function(
    response_time: np.ndarray,
    relative_surface_acceleration: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Calculate the absolute surface-to-base transfer function."""
    motion_directory = Path(__file__).resolve().parents[1] / "inputs" / "motions"
    if not motion_directory.is_dir():
        motion_directory = motions_dir()
    input_time = np.loadtxt(motion_directory / "FrequencySweep.time")
    input_acceleration = (
        np.loadtxt(motion_directory / "FrequencySweep.acc") * GRAVITY
    )
    base_acceleration = np.interp(response_time, input_time, input_acceleration)
    absolute_surface_acceleration = relative_surface_acceleration + base_acceleration

    dt = float(np.mean(np.diff(response_time)))
    frequency = np.fft.rfftfreq(response_time.size, d=dt)
    base_spectrum = np.fft.rfft(base_acceleration)
    surface_spectrum = np.fft.rfft(absolute_surface_acceleration)
    transfer_function = np.divide(
        surface_spectrum,
        base_spectrum,
        out=np.full_like(surface_spectrum, np.nan),
        where=np.abs(base_spectrum) > np.finfo(float).eps,
    )
    return frequency, transfer_function


def compute_analytical_transfer_function() -> tuple[np.ndarray, np.ndarray]:
    """Calculate the analytical response for the three physical strata."""
    soil_profile = [
        {
            "h": 2.0,
            "vs": 144.2535646321813,
            "rho": 19.8 * 1_000.0 / GRAVITY,
            "damping": 0.03,
            "damping_type": "rayleigh",
            "f1": 2.76,
            "f2": 13.84,
        },
        {
            "h": 6.0,
            "vs": 196.2675276462639,
            "rho": 19.1 * 1_000.0 / GRAVITY,
            "damping": 0.03,
            "damping_type": "rayleigh",
            "f1": 2.76,
            "f2": 13.84,
        },
        {
            "h": 10.0,
            "vs": 267.3633200780943,
            "rho": 19.9 * 1_000.0 / GRAVITY,
            "damping": 0.03,
            "damping_type": "rayleigh",
            "f1": 2.76,
            "f2": 13.84,
        },
    ]
    rock = {"vs": 8_000.0, "rho": 2_000.0, "damping": 0.0}
    frequency, transfer_function, _ = TransferFunction(
        soil_profile=soil_profile,
        rock=rock,
        f_max=MAX_FREQUENCY,
    ).compute()
    return frequency, transfer_function


def save_transfer_function_plot(
    numerical_frequency: np.ndarray,
    numerical_transfer_function: np.ndarray,
    analytical_frequency: np.ndarray,
    analytical_transfer_function: np.ndarray,
    output_file: Path,
) -> None:
    """Save the numerical and analytical amplification comparison."""
    frequency_mask = (
        (numerical_frequency > 0.0) & (numerical_frequency <= MAX_FREQUENCY)
    )
    figure, axis = plt.subplots(figsize=(9.0, 4.8), constrained_layout=True)
    axis.plot(
        numerical_frequency[frequency_mask],
        np.abs(numerical_transfer_function[frequency_mask]),
        color="#315c6d",
        linewidth=1.7,
        label="Numerical",
    )
    axis.plot(
        analytical_frequency,
        np.abs(analytical_transfer_function),
        color="#b65f3a",
        linewidth=1.5,
        linestyle="--",
        label="Analytical",
    )
    axis.set(xlabel="Frequency (Hz)", ylabel="Amplification, |TF(f)|")
    axis.set_xlim(0.0, MAX_FREQUENCY)
    axis.grid(alpha=0.25)
    axis.legend(frameon=False)
    figure.savefig(output_file, dpi=180)
    plt.close(figure)


def save_response_movie(
    results: fm.results.ResultSet,
    output_file: Path,
    *,
    deformation_scale: float = DEFORMATION_SCALE,
    stride: int = MOVIE_STRIDE,
    frame_rate: int = MOVIE_FRAME_RATE,
) -> None:
    """Save an amplified deformation animation colored by physical stratum."""
    for partition in range(results.number_of_partitions):
        mesh = results.mesh(partition)
        cell_elevation = mesh.cell_centers().points[:, 2]
        material_layer = np.full(mesh.n_cells, 2, dtype=int)
        material_layer[cell_elevation < -2.0] = 1
        material_layer[cell_elevation < -8.0] = 0
        mesh.cell_data["Physical layer"] = material_layer

    renderer = results.deformation_renderer()
    renderer.deform_by("displacement", scale=deformation_scale)
    renderer.color_by(
        "Physical layer",
        location="cell",
        categories=True,
        cmap=["#315c6d", "#c59652", "#b65f3a"],
        show_scalar_bar=False,
    )
    renderer.set_view(
        background="#f6f4ef",
    )
    renderer.write(
        output_file,
        stride=stride,
        frame_rate=frame_rate,
    )


# --8<-- [start:post-processing-workflow]
def generate_results(run=None) -> tuple[Path, ...]:
    """Plot the response of a saved run or an older OpenSees export.

    Args:
        run: Completed Femora run. Omit for the original OpenSees results folder.

    Returns:
        Paths to the generated figures.
    """
    POSTPROCESS_DIR.mkdir(parents=True, exist_ok=True)
    result_pattern = str(RESULTS_DIR / "site_response*.vtkhdf")
    with (run["column"].open() if run is not None else fm.results.open(result_pattern)) as results:
        surface = results.nearest_point(
            SURFACE_COORDINATE,
            tolerance=1.0e-6,
        )
        surface_acceleration = results.point_history(
            "acceleration",
            surface,
            component="x",
        )

        times = results.times
        if run is not None:
            # Match the uniform sample times used in the column example.
            grid = np.arange(0.0, 50.0 - 0.002, 0.002) + 0.002
            surface_acceleration = np.interp(grid, times, surface_acceleration)
            times = grid
        numerical_frequency, numerical_tf = compute_numerical_transfer_function(times, surface_acceleration)
        analytical_frequency, analytical_tf = compute_analytical_transfer_function()
        save_transfer_function_plot(
            numerical_frequency,
            numerical_tf,
            analytical_frequency,
            analytical_tf,
            POSTPROCESS_DIR / "transfer-function-comparison.png",
        )
    return (POSTPROCESS_DIR / "transfer-function-comparison.png",)


def generate_animations(run=None) -> tuple[Path, ...]:
    """Animate the displacement field.

    Args:
        run: Completed Femora run. Omit for the original OpenSees results folder.

    Returns:
        Paths to the generated movies.
    """
    POSTPROCESS_DIR.mkdir(parents=True, exist_ok=True)
    result_pattern = str(RESULTS_DIR / "site_response*.vtkhdf")
    with (run["site_response"].open() if run is not None else fm.results.open(result_pattern)) as results:
        save_response_movie(results, POSTPROCESS_DIR / "response.mp4")
    return (POSTPROCESS_DIR / "response.mp4",)
# --8<-- [end:post-processing-workflow]


# --8<-- [start:notebook-workflow]
def main() -> None:
    """Generate all documented post-processing outputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", help="Run directory or results.json from model.run()")
    parser.add_argument("--plot-only", action="store_true")
    args = parser.parse_args()
    run = fm.results.load(args.run) if args.run else None
    generated = generate_results(run)
    if not args.plot_only:
        generated += generate_animations(run)
    print("Post-processing outputs:")
    for output in generated:
        print(f"  {output.resolve()}")
# --8<-- [end:notebook-workflow]


if __name__ == "__main__":
    main()
