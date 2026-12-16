"""Local execution and bounded access to recorder data."""

import json
import shutil
import sys
from pathlib import Path

import h5py
import numpy as np
import pytest

import femora as fm
from femora.io.run_model import _executable
from femora.runtime import RuntimeExecutionError, RuntimeSetupError


def cantilever(tmp_path):
    model = fm.Model(model_path=str(tmp_path))
    section = model.section.beam.elastic(
        user_name="section", E=200e9, A=0.04, Iz=1.333333333e-4, Iy=1.333333333e-4,
        G=76.923e9, J=2.25e-4,
    )
    axes = model.transformation.transformation3d(
        transf_type="Linear", vecxz_x=0.0, vecxz_y=0.0, vecxz_z=1.0,
    )
    beam = model.element.beam.disp(ndof=6, section=section, transformation=axes, numIntgrPts=2)
    model.meshpart.line.single_line(
        user_name="beam", element=beam, x0=0., y0=0., z0=0., x1=4., y1=0., z1=0., number_of_lines=4,
    )
    model.assembler.create_section(["beam"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_x(xCoordinate=0., dofs=[1]*6, tol=1e-9)
    tip = model.mask.nodes.near_point(point=(4., 0., 0.), radius=1e-9)
    load = model.pattern.plain(time_series=model.time_series.linear(factor=1.))
    load.add_load.node(node_mask=tip, values=[0., 0., -1000., 0., 0., 0.])
    model.process.add_step(load)
    return model


@pytest.fixture
def solver():
    try:
        return _executable()
    except RuntimeSetupError as exc:
        pytest.skip(str(exc))


@pytest.mark.parametrize("count", [0, 1, 2])
def test_real_run(tmp_path, solver, count):
    model = cantilever(tmp_path)
    model.set_results_folder("records")
    beam = model.recorder.vtkhdf(file_base_name="beam.vtkhdf", resp_types=["disp"])
    station = model.recorder.vtkhdf(name="tip", resp_types=["disp"], nodes=[5], delta_t=0.2)
    for recorder in (beam, station)[:count]:
        model.process.add_step(recorder)
    model.process.add_step(model.analysis.static(steps=10))
    run = model.run()
    assert run.model_file.is_file() and run.log_file.is_file()
    assert run.output_dir.parent == tmp_path.resolve()
    assert run.elapsed_time > 0 and run.solver == "FemoraX"
    assert len(run) == count
    assert str(tmp_path) not in run.manifest.read_text()
    assert model.get_results_folder() == "records"
    if count != 1:
        with pytest.raises(ValueError):
            run.open()
    if count:
        assert run[beam] is run["beam"]
        with run[beam].open() as response:
            assert response.number_of_steps == 10
            tip = response.nearest_point((4., 0., 0.))
            uz = response.point_history("displacement", tip, "z")
            np.testing.assert_allclose(uz, -8.000000002e-4 * response.times, rtol=1e-9)
            assert response.readers[0]._mesh is None
    if count == 1:
        assert run.single is run[beam]
        with run.open() as data:
            assert data.number_of_steps == 10
        with pytest.raises(KeyError):
            run[station]
    if count == 2:
        with run[station].open() as data:
            assert data.number_of_steps < 10
            assert data.readers[0].number_of_points == 1
        second = model.run()
        assert second.output_dir != run.output_dir
        moved = tmp_path / "moved"
        shutil.move(run.output_dir, moved)
        with fm.results.load(moved)["tip"].open() as data:
            assert data.point_history("displacement", node_tag=5, component="z")[-1] < 0


def test_external_manifest_is_lazy(tmp_path):
    data = dict(version=1, solver="external", status="completed", model_file="input",
                log_file="log", elapsed_time=0, recorders={
                    "domain": dict(format="visit", path="domain.visit"),
                    "parts": dict(format="custom", paths=["a", "b"]),
                })
    file = tmp_path / "results.json"
    file.write_text(json.dumps(data))
    run = fm.results.load(file)
    assert run["domain"].path == tmp_path / "domain.visit"
    assert len(run["parts"].paths) == 2
    with pytest.raises(FileNotFoundError):
        run["domain"].open()
    run["domain"].path.touch()
    with pytest.raises(fm.results.ResultFormatError):
        run["domain"].open()
    data["version"] = 2
    file.write_text(json.dumps(data))
    with pytest.raises(fm.results.ResultFormatError):
        fm.results.load(file)


def test_sparse_large_output(tmp_path):
    # The logical frame exceeds 2^31 rows. HDF5 only allocates written chunks.
    n = 2**31 + 7
    path = tmp_path / "sparse.vtkhdf"
    with h5py.File(path, "w") as f:
        v = f.create_group("VTKHDF")
        v.create_dataset("Points", shape=(n, 3), chunks=(64, 3), dtype="f8")
        v["NumberOfPoints"] = [n]
        v["Steps/Values"] = [0., 1.]
        v["Steps/PointDataOffsets/displacement"] = [0, n]
        field = v.create_dataset("PointData/displacement", shape=(2*n, 3), chunks=(64, 3), dtype="f8")
        field[-1, 2] = 42.
    with fm.results.open(path) as data:
        blocks = list(data.iter_blocks("displacement", start=n-5, chunk_size=2, component="z"))
        assert [len(a) for a in blocks] == [2, 2, 1]
        assert blocks[-1][0] == 42.
        assert data.readers[0]._mesh is None
        with pytest.raises(ValueError):
            list(data.iter_blocks("displacement", chunk_size=0))


def test_duplicate_output(tmp_path, monkeypatch):
    monkeypatch.setenv("FEMORA_FEMORAX", sys.executable)
    model = cantilever(tmp_path)
    for key in ("a", "b"):
        model.process.add_step(model.recorder.vtkhdf(name=key, file_base_name="same", resp_types=["disp"]))
    with pytest.raises(ValueError, match="Conflicting recorder"):
        model.run()


def test_failure_leaves_no_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("FEMORA_FEMORAX", sys.executable)
    with pytest.raises(RuntimeExecutionError, match="run.log"):
        cantilever(tmp_path).run()
    assert not list(tmp_path.rglob("results.json"))


def test_missing_output_never_reuses_previous_run(tmp_path, monkeypatch):
    from femora.io import run_model

    model = cantilever(tmp_path)
    model.process.add_step(model.recorder.vtkhdf(name="beam", resp_types=["disp"]))
    model.process.add_step(model.analysis.static(steps=10))
    (tmp_path / "beam0.vtkhdf").touch()
    monkeypatch.setattr(run_model, "_executable", lambda: Path(sys.executable))
    # Simulate a successful exit without writing any files.
    from subprocess import Popen

    def no_output(command, **kwargs):
        return Popen([sys.executable, "-c", "pass"], **kwargs)

    monkeypatch.setattr(run_model.subprocess, "Popen", no_output)
    with pytest.raises(RuntimeExecutionError, match="No output"):
        model.run()
    assert not list(tmp_path.rglob("results.json"))


def test_named_external_reader_and_partition_selection(tmp_path):
    from femora.results.registry import ResultReaderRegistry

    (tmp_path / "local").touch()
    data = dict(version=1, solver="external", status="completed", model_file="input",
                log_file="log", elapsed_time=0, recorders={
                    "stations": dict(format="test_reader", paths=["absent", "local"]),
                })
    (tmp_path / "results.json").write_text(json.dumps(data))
    run = fm.results.load(tmp_path)
    registry = ResultReaderRegistry()

    class ExternalReader:
        def __init__(self, path):
            self.path = path

        def close(self):
            pass

    registry.register("test_reader", ExternalReader)
    with run.open(partition=1, registry=registry) as data:
        assert data.paths == (tmp_path / "local",)


def test_tag_history_and_cell_blocks(tmp_path):
    path = tmp_path / "sample.vtkhdf"
    with h5py.File(path, "w") as f:
        root = f.create_group("VTKHDF")
        root["Points"] = np.zeros((2, 3))
        root["NumberOfPoints"] = [2]
        root["NumberOfCells"] = [2]
        root["Steps/Values"] = [0., 1.]
        root["Steps/PointDataOffsets/nodeTags"] = [0, 0]
        root["Steps/PointDataOffsets/displacement"] = [0, 2]
        root["Steps/CellDataOffsets/stress3D6"] = [0, 2]
        root["PointData/nodeTags"] = [123, 2**40]
        root["PointData/displacement"] = np.arange(12).reshape(4, 3)
        root["CellData/stress3D6"] = np.arange(24).reshape(4, 6)
    with fm.results.open(path) as result:
        assert list(result.point_history("displacement", node_tag=2**40, component="z")) == [5, 11]
        blocks = result.iter_blocks("stress3D6", location="cell", chunk_size=1, component=5)
        assert np.concatenate(list(blocks)).tolist() == [17, 23]
        with pytest.raises(KeyError):
            result.point_history("displacement", node_tag=456)
