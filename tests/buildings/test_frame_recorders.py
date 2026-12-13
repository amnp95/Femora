import pytest

from femora import Model
from femora.tools.buildings import SteelConcentricallyBracedFrame3D


@pytest.fixture
def assembled():
    model = Model()
    model.clear_model()
    material = model.material.uniaxial.elastic(E=200e6)
    frame = SteelConcentricallyBracedFrame3D(num_stories=1, x_bays=[8], y_bays=[8])
    frame.build(model, material, G=76.923e6)
    model.assembler.create_section(meshparts=[frame.name_prefix], num_partitions=1, partition_algorithm="kd-tree")
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    return model, frame


def test_vtkhdf_default_and_scope(assembled):
    model, frame = assembled
    recorder = frame.get_recorders(model)
    assert recorder.resp_types == ["disp", "vel", "accel", "force3D", "localForce3D"]
    assert recorder.region is frame.region
    recorder = frame.get_recorders(model, whole_model=True)
    assert recorder.region is None


def test_vtkhdf_aliases_return_one_recorder(assembled):
    model, frame = assembled
    recorder = frame.get_recorders(model, node_responses=["displacement", "acceleration"],
                                   element_responses=["force", "localForce"])
    assert recorder.resp_types == ["disp", "accel", "force3D", "localForce3D"]


def test_alternate_formats_and_fallbacks_are_not_accepted(assembled):
    model, frame = assembled
    with pytest.raises(TypeError):
        frame.get_recorders(model, recorder_format="mpco")
    with pytest.raises(TypeError):
        frame.get_recorders(model, force_fallback=True)


@pytest.mark.parametrize("assign_first", [True, False])
def test_diaphragm_mass_damping_exports(assembled, tmp_path, assign_first):
    import h5py

    model, frame = assembled
    damping = model.damping.rayleigh(alphaM=0.25)
    if assign_first:
        frame.region.damping = damping
    frame.create_rigid_diaphragms(model, verbose=False)
    if not assign_first:
        frame.region.damping = damping

    master, = frame.region.additional_nodes
    assert master == frame._com_node_tags[0]
    frame.region.add_nodes([master, master])
    model.process.add_step(model.analysis.gravity())
    model.export(str(tmp_path / "frame.femorax.h5"))
    with h5py.File(tmp_path / "frame.femorax.h5") as data:
        group = data["damping/rayleigh/000000"]
        assert group["nodes"][:].tolist() == [master]
        assert group.attrs["alphaM"] == 0.25

    model.export_to_tcl(str(tmp_path / "frame.tcl"))
    lines = (tmp_path / "frame.tcl").read_text().splitlines()
    command, = [line for line in lines if "-nodeOnly" in line]
    assert command.endswith(f" -nodeOnly {master} -rayleigh 0.25 0 0 0")
    assert int(command.split()[1]) != frame.region.tag


def test_diaphragm_region_opt_out(assembled):
    model, frame = assembled
    frame.create_rigid_diaphragms(model, verbose=False, include_masters_in_region=False)
    assert frame._com_node_tags
    assert frame.region.additional_nodes == ()


def test_uniform_damping_stays_on_elements(assembled, tmp_path):
    import h5py

    model, frame = assembled
    frame.create_rigid_diaphragms(model, verbose=False)
    frame.region.damping = model.damping.uniform(dampingRatio=0.02, freql=1, freq2=5)
    model.process.add_step(model.analysis.gravity())
    model.export(str(tmp_path / "frame.femorax.h5"))
    with h5py.File(tmp_path / "frame.femorax.h5") as data:
        assert "nodes" not in data["damping/uniform/000000"]
    model.export_to_tcl(str(tmp_path / "frame.tcl"))
    assert "-nodeOnly" not in (tmp_path / "frame.tcl").read_text()
