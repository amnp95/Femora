"""Smoke-test the top-to-bottom tutorial without importing it as a library."""
import ast
import os
from pathlib import Path
import subprocess

import pytest


EXAMPLES = Path(__file__).resolve().parents[2] / "examples/buildings"


@pytest.mark.parametrize("analysis_type", ["pushover", "earthquake"])
@pytest.mark.parametrize("nonlinear", [False, True])
def test_simple_frame_exports_and_postprocesses(tmp_path, monkeypatch, analysis_type, nonlinear):
    if analysis_type == "earthquake":
        # The earthquake case asks FemoraX for the building's modes (its Rayleigh damping).
        from femora.io.run_model import _executable
        from femora.runtime import RuntimeSetupError
        try:
            _executable()
        except RuntimeSetupError:
            pytest.skip("FemoraX not found: the earthquake case needs the building's modes")
    monkeypatch.chdir(tmp_path)
    path = EXAMPLES / "steel_concentrically_braced_frame_3d.py"
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source.split("results = model.run()")[0])
    assert not any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in ast.walk(tree))
    settings = dict(analysis_type=analysis_type, nonlinear=nonlinear,
                    push_steps=3, target_base_shear=300, final_time=0.03)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in settings:
                node.value = ast.Constant(settings[name])
    namespace = {"__file__": str(path)}
    exec(compile(ast.fix_missing_locations(tree), str(path), "exec"), namespace)
    namespace["model"].export_to_tcl("frame.tcl")
    namespace["building"].export_metadata(
        namespace["model"], "building.structure.h5", units=namespace["units"]
    )
    tcl = (tmp_path / "frame.tcl").read_text(encoding="utf-8")
    assert "force3D localForce3D" in tcl
    assert "recorder Node" not in tcl
    executable = os.environ.get("FEMORA_OPENSEES")
    if not executable:
        return
    subprocess.run([executable, str(tmp_path / "frame.tcl")], check=True, capture_output=True)
    assert list(tmp_path.glob("response*.vtkhdf"))
    from femora.results import BuildingResults
    with BuildingResults.open(str(tmp_path / "response*.vtkhdf"),
                              metadata=tmp_path / "building.structure.h5") as response:
        assert len(response.floor_displacement("x")) >= 3
        assert response.base_shear("x").abs().max().iloc[0] > 0


@pytest.mark.parametrize("analysis_type", ["pushover", "earthquake"])
def test_simple_frame_runs_in_femora(tmp_path, monkeypatch, analysis_type):
    if not os.environ.get("FEMORA_FEMORAX"):
        pytest.skip("Set FEMORA_FEMORAX to run the solver smoke test")
    monkeypatch.chdir(tmp_path)
    path = EXAMPLES / "steel_concentrically_braced_frame_3d.py"
    source = path.read_text().replace('analysis_type = "earthquake"', f'analysis_type = "{analysis_type}"')
    source = source.replace("final_time = 42.01", "final_time = 0.03")
    source = source.replace("push_steps = 60", "push_steps = 3")
    source = source.replace("target_base_shear = 5000", "target_base_shear = 300")
    source = source.replace("plot_response = False", "plot_response = True")
    source = source.replace("save_csv = False", "save_csv = True")
    monkeypatch.setenv("MPLBACKEND", "Agg")
    namespace = {"__file__": str(path)}
    exec(compile(source, str(path), "exec"), namespace)
    from femora.results import load
    run = namespace["results"]
    assert (run.output_dir / "processed/summary.csv").exists()
    assert (run.output_dir / f"{analysis_type}.png").exists()
    with namespace["building"].get_results(run) as response:
        assert response.metadata["units"]["force"] == "kN"
    moved = run.output_dir.rename(tmp_path / "moved")
    with load(moved)["response"].open() as response:
        assert response.interstory_drift("x").equals(namespace["drift"])
    with load(moved).open(raw=True) as raw:
        assert raw.number_of_steps == len(namespace["roof"])
    assert not list(tmp_path.rglob("*.tcl"))
    if analysis_type == "pushover":
        assert len(namespace["roof"]) == 3
        assert abs(namespace["shear"].iloc[-1]) == pytest.approx(300, rel=1e-5)
    else:
        assert len(namespace["roof"]) == 3


@pytest.mark.skipif(not os.environ.get("FEMORA_FEMORAX"), reason="FemoraX not configured")
def test_frame_initial_modes(tmp_path, monkeypatch):
    """Check the assembled frame, including motion at constrained joints."""
    import numpy as np

    monkeypatch.chdir(tmp_path)
    path = EXAMPLES / "steel_concentrically_braced_frame_3d.py"
    source = path.read_text().split("# Define the loads")[0]
    ns = {"__file__": str(path)}
    exec(compile(source, str(path), "exec"), ns)
    building, model = ns["building"], ns["model"]
    model.process.add_step(model.actions.set_time(5.0), "Keep this step")
    modes = building.get_modes(num_modes=6)
    np.testing.assert_allclose(modes.frequencies, [
        1.76011853, 1.76484972, 2.90401019, 5.55093749, 5.56559099, 9.12267816,
    ], rtol=1e-8)
    np.testing.assert_allclose(modes.periods * modes.frequencies, 1)
    vectors = modes["eigenvectors"]
    assert vectors.shape == (6, 101, 6)
    xyz = modes["node_coordinates"]
    np.testing.assert_array_equal(vectors[:, xyz[:, 2] == 0], 0)
    roof = xyz[:, 2] == xyz[:, 2].max()
    center = roof & np.all(xyz[:, :2] == [12, 12], axis=1)
    corners = vectors[:, roof & ~center, :2]
    np.testing.assert_allclose(corners.mean(axis=1), vectors[:, center, :2][:, 0], atol=1e-12)
    assert len(model.process) == 1
    with pytest.raises(ValueError, match="positive integer"):
        building.get_modes(0)
    with pytest.raises(RuntimeError, match="more modes"):
        building.get_modes(256)

    if os.environ.get("FEMORA_OPENSEES"):
        reference = building.get_modes(num_modes=6, backend="opensees")
        np.testing.assert_allclose(modes.frequencies, reference.frequencies, rtol=1e-8)
        for a, b in zip(vectors, reference["eigenvectors"]):
            pivot = np.unravel_index(abs(a).argmax(), a.shape)
            np.testing.assert_allclose(a / a[pivot], b / b[pivot], atol=1e-7)
        assert len(model.process) == 1
