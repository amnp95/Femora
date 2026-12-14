"""Publish the layered domain mesh and eight OpenSeesMP partitions."""

import json
import os
from pathlib import Path
import runpy
import tempfile
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "examples/site_response/partitioned_layered_soil_domain.py"
DESTINATION = ROOT / "website/docs/assets/examples/partitioned-layered-soil-domain"


def main():
    """Store the grid axes and one METIS partition number per brick."""
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, FEMORA_EXAMPLE_PARTITIONS="8"):
        try:
            os.chdir(work)
            mesh = runpy.run_path(str(SOURCE))["model"].assembled_mesh
        finally:
            os.chdir(previous)

    axes = [np.unique(axis) for axis in mesh.points.T]
    centers = mesh.cell_centers().points
    # The viewer visits x first, then y and z.
    order = np.lexsort(centers.T)
    ranks = np.asarray(mesh.cell_data["Core"], dtype=int)[order]
    assert len(ranks) == np.prod([len(axis) - 1 for axis in axes])
    assert set(ranks) == set(range(8))
    data = {key: axis.astype(float).round(6).tolist() for key, axis in zip("xyz", axes)}
    data["partitions"] = ranks.tolist()
    DESTINATION.mkdir(parents=True, exist_ok=True)
    (DESTINATION / "mesh.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
