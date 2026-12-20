"""Render the dynamic pile example's three boundaries side by side as one movie.

Each boundary takes minutes to run, so this script reads finished runs instead
of running the example. Run the example once with each ``BOUNDARY``, then:

    python scripts/dynamic_pile_movie.py example_outputs/dynamic_pile_soil_interaction

Each boundary's newest run below ``fixed``, ``pml`` and ``rayleigh`` is read.
The movie shows the section at y = 0 of the three runs at the same instants,
colored by the x displacement, with the pile and its head mass drawn at an
exaggerated displacement scale, above the three pile-head histories. The color
range shows the waves the pile radiates and the boundaries return; the incoming
pulse exceeds it while it passes.
"""

import argparse
from pathlib import Path

import imageio_ffmpeg
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
import numpy as np
import pyvista as pv

from dynamic_pile_plots import BOUNDARIES, newest_run


ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "website/docs/assets/examples/dynamic-pile-soil-interaction/boundaries.mp4"
DURATION = 3.0  # Simulated seconds shown.
FRAME_STEP = 0.005  # Simulated seconds between frames: shear waves cross the soil box in about 0.07 s.
FPS = 30
DEFORMATION = 150.0  # Exaggeration of the pile's displacement.
LIMIT = 0.5  # Color range of the x displacement, mm.
# The page's plot colors and line styles of the three boundaries.
STYLES = {"Fixed": ("#00699d", "-"), "PML": ("#ba4d00", "--"), "Rayleigh": ("#007861", "-")}
HEAD = (0.0, 0.0, 2.0)


def section(results, times):
    """Read the section at y = 0 and the pile at the given instants.

    Args:
        results: A completed run of the example.
        times: Instants to show, in seconds.

    Returns:
        The section's node grid (x and z, shape ``(nz, nx)``), per instant its
        x displacements and the pile's x and z displacements, the pile's nodes
        (x and z) ordered from tip to head, the recorded times and the pile
        head's x displacement at each.
    """
    with results["response"].open() as recorded:
        mesh = recorded.mesh()
        recorded_times = np.asarray(recorded.times)
        if times[0] < recorded_times[0] or times[-1] > recorded_times[-1]:
            raise ValueError("The run does not cover the movie's instants")
        # Each run records at its own instants: interpolate linearly between the two around each frame.
        after = np.searchsorted(recorded_times, times).clip(1, len(recorded_times) - 1)
        weight = (times - recorded_times[after - 1]) / (recorded_times[after] - recorded_times[after - 1])
        lines = mesh.extract_cells(np.flatnonzero(mesh.celltypes == pv.CellType.LINE))
        pile = np.unique(lines["vtkOriginalPointIds"])
        pile = pile[np.argsort(mesh.points[pile, 2])]
        soil = np.setdiff1d(np.flatnonzero(np.abs(mesh.points[:, 1]) < 1.0e-6), pile)
        # A PML layer has its own nodes on the soil's faces, tied to the soil's: keep one per place.
        soil = soil[np.unique(mesh.points[soil].round(6), axis=0, return_index=True)[1]]
        x = np.unique(mesh.points[soil, 0].round(6))
        z = np.unique(mesh.points[soil, 2].round(6))
        if len(x) * len(z) != len(soil):
            raise ValueError("Expected a full grid of nodes at y = 0")
        # Rows of constant z, sorted on rounded coordinates: the mesh parts' nodes differ in the last digits.
        rounded = mesh.points[soil].round(6)
        order = soil[np.lexsort((rounded[:, 0], rounded[:, 2]))]
        shape = (len(z), len(x))
        read = {}

        def displacement(step):
            """Return one recorded step's displacements, reading each step once."""
            if step not in read:
                if len(read) > 2:
                    read.clear()
                read[step] = np.concatenate(list(recorded.iter_blocks("displacement", step=int(step))))
            return read[step]

        frames = []
        for step, w in zip(after, weight):
            u = (1.0 - w) * displacement(step - 1) + w * displacement(step)
            frames.append((u[order, 0].reshape(shape), u[pile, 0], u[pile, 2]))
        head = recorded.nearest_point(HEAD, tolerance=1.0e-6)
        history = np.asarray(recorded.point_history("displacement", head, component="x"))
    grid = (mesh.points[order, 0].reshape(shape), mesh.points[order, 2].reshape(shape))
    return grid, frames, mesh.points[pile][:, [0, 2]], recorded_times, history


def main():
    """Read the three runs and write the movie."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", type=Path, nargs="?", default=Path("example_outputs/dynamic_pile_soil_interaction"),
                        help="Folder holding the example's fixed, pml and rayleigh runs")
    parser.add_argument("--output", type=Path, default=DESTINATION, help="Movie file to write")
    args = parser.parse_args()

    times = np.arange(1, round(DURATION / FRAME_STEP) + 1) * FRAME_STEP
    cases = {label: section(newest_run(args.runs, folder), times) for folder, label in BOUNDARIES}

    plt.rcParams.update({"font.size": 11, "animation.ffmpeg_path": imageio_ffmpeg.get_ffmpeg_exe()})
    figure = plt.figure(figsize=(12, 6.2), dpi=100, layout="constrained")
    rows = figure.add_gridspec(2, 3, height_ratios=(2.2, 1))
    panels = [figure.add_subplot(rows[0, i]) for i in range(3)]
    history = figure.add_subplot(rows[1, :])
    color = plt.get_cmap("RdBu_r")
    norm = matplotlib.colors.Normalize(-LIMIT, LIMIT)
    figure.colorbar(matplotlib.cm.ScalarMappable(norm, color), ax=panels, shrink=.8, pad=.01,
                    extend="both", label="x displacement (mm)")
    title = figure.suptitle("")

    for axis, (label, (grid, _, _, _, _)) in zip(panels, cases.items()):
        axis.set_title(label, fontweight="bold")
        axis.set_aspect("equal")
        axis.set_xlim(-12.0, 12.0)
        axis.set_ylim(-12.0, 3.0)
        axis.set_xlabel("x (m)")
        # The physical soil's sides and base, the ground surface and the fixed exterior faces.
        axis.plot([-8, -8, 8, 8], [0, -8, -8, 0], color="0.35", lw=.8, ls=":")
        left, right, base = grid[0].min(), grid[0].max(), grid[1].min()
        axis.plot([left, right], [0, 0], color="0.35", lw=.8)
        axis.plot([left, left, right, right], [0, base, base, 0], color="black", lw=2)
    panels[0].set_ylabel("z (m)")
    for label, (_, _, _, recorded_times, head) in cases.items():
        shown = recorded_times <= DURATION
        history.plot(recorded_times[shown], 1000.0 * head[shown], color=STYLES[label][0],
                     ls=STYLES[label][1], lw=1.4, label=label)
    history.set_xlim(0.0, DURATION)
    history.set_xlabel("Time (s)")
    history.set_ylabel("Pile head, x (mm)")
    history.grid(alpha=.3)
    history.legend(loc="lower center", bbox_to_anchor=(.5, 1.0), ncols=3, frameon=False)
    cursor = history.axvline(0.0, color="black", lw=1)
    artists = []

    def draw(index):
        """Draw one instant in the three sections and the histories."""
        for artist in artists:
            artist.remove()
        artists.clear()
        for axis, (grid, frames, pile, _, _) in zip(panels, cases.values()):
            ux, pile_x, pile_z = frames[index]
            artists.append(axis.pcolormesh(*grid, 1000.0 * ux, cmap=color, norm=norm, shading="gouraud"))
            x, z = pile[:, 0] + DEFORMATION * pile_x, pile[:, 1] + DEFORMATION * pile_z
            artists.extend(axis.plot(x, z, color="black", lw=3, solid_capstyle="round"))
            # The head mass sits on the pile's top node.
            artists.extend(axis.plot(x[-1], z[-1], marker="o", markersize=13, color="black",
                                     markeredgecolor="white", markeredgewidth=1.5))
        cursor.set_xdata([times[index]])
        title.set_text(f"t = {times[index]:.3f} s   (pile displacement × {DEFORMATION:.0f})")

    writer = FFMpegWriter(fps=FPS, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-crf", "26"])
    with writer.saving(figure, str(args.output), dpi=100):
        for index in range(len(times)):
            draw(index)
            writer.grab_frame()
    print(f"Wrote {args.output} ({len(times)} frames, {args.output.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
