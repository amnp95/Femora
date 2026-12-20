# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

from __future__ import annotations

import os
import weakref
from importlib import metadata
from typing import TYPE_CHECKING, Any, List

import numpy as np

from femora.components.actions.action import RemoveRecordersAction
from femora.components.analysis.analysis import Analysis
from femora.components.analysis.stages import DynamicStage, GravityStage, StaticStage
from femora.components.constraint.mp_constraints import EqualDOF, RigidDiaphragm, RigidLink
from femora.components.damping.dampings import RayleighDamping, UniformDamping
from femora.components.element.asd_embedded_node import ASDEmbeddedNodeElement3D
from femora.components.element.embedded_node_contact import EmbeddedNodeContact3D
from femora.components.element.ghost_node import GhostNodeElement
from femora.components.interface.embedded_beam_solid_interface import EmbeddedBeamSolidInterface
from femora.components.interface.embedded_node_interface import EmbeddedNodeInterface
from femora.core.action_base import Action
from femora.core.pattern_base import Pattern
from femora.core.recorder_base import Recorder
from femora.io.model_file import SCHEMA_VERSION, ModelFile, export_component, unsupported

if TYPE_CHECKING:
    from femora.core.model import Model


def export_model(model: "Model", filename: str | None = None) -> bool:
    """Write the model as a FemoraX model file.

    The file holds the whole assembled model in one HDF5 file: nodes,
    materials, element definitions with their connectivity, nodal masses,
    constraints, damping, time series, load patterns, recorders and the ordered
    process. Node and element tags are the ones the Tcl export writes, so
    results of the two solvers can be compared tag by tag. Partitions are
    ignored: FemoraX divides the model among its own processes.

    Args:
        model: Femora Model instance with an assembled mesh.
        filename: Path of the model file. If None, uses
            ``<model_path>/<model_name>.femorax.h5``.

    Returns:
        bool: True on success. Failures raise exceptions, and no partial file
        is left behind.

    Raises:
        ValueError: If no filename is provided and model_name/model_path are
            not set, if the mesh is not assembled, or if a component holds
            values the model file cannot express.
        NotImplementedError: If the model uses a component that the model-file
            export does not support yet.
    """
    if filename is None:
        if model.model_name is None or model.model_path is None:
            raise ValueError("Either provide a filename or set model_name and model_path")
        filename = os.path.join(model.model_path, f"{model.model_name}.femorax.h5")
    if model.assembled_mesh is None:
        raise ValueError("No mesh found\n Please assemble the mesh first")
    os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
    try:
        with ModelFile(filename) as out:
            _write_model(model, out)
    except BaseException:
        if os.path.exists(filename):
            os.remove(filename)
        raise
    return True


def _write_model(model: "Model", out: ModelFile) -> None:
    """Write every part of the model into an open model file.

    Args:
        model: Femora Model instance with an assembled mesh.
        out: Root group of the model file.

    Raises:
        NotImplementedError: If the model holds a component without a
            model-file export.
    """
    mesh = model.assembled_mesh
    node_tags = np.arange(model.get_start_node_tag(), model.get_start_node_tag() + mesh.n_points)
    element_tags = np.arange(model.get_start_ele_tag(), model.get_start_ele_tag() + mesh.n_cells)
    coordinates = np.asarray(mesh.points, dtype=np.float64)
    ndf = _node_dofs(mesh)

    out.attributes(
        schema_version=list(SCHEMA_VERSION),
        ndm=3,
        generator=_generator(),
        model_name=model.model_name or "",
    )
    nodes = out.group("nodes")
    nodes.dataset("tags", node_tags, "int32")
    nodes.dataset("coords", coordinates, "float64")
    nodes.dataset("ndf", ndf, "int32")

    out.group("materials/nd")
    for tag, material in model.material.get_all().items():
        kind = "nd" if material.material_type == "nDMaterial" else "uniaxial"
        export_component(material, out.group(f"materials/{kind}/{tag}", femora_name=material.user_name))
    for transformation in model.transformation:
        export_component(transformation, out.group(f"transformations/{transformation.tag}"))
    for tag, section in model.section.get_all().items():
        export_component(section, out.group(f"sections/{tag}", femora_name=section.user_name))

    _write_elements(model, out, node_tags, element_tags)
    _write_mass(mesh, out, node_tags, ndf)
    _write_constraints(model, out, node_tags, coordinates, ndf)
    _write_interfaces(model, out)
    _write_damping(model, out, element_tags)
    for series in model.time_series:
        export_component(series, out.group(f"time_series/{series.tag}"))
    _write_process(model, out)


def _node_dofs(mesh: Any) -> np.ndarray:
    """Return the number of DOFs of every node, with ghost-node sentinels resolved.

    Args:
        mesh: Assembled PyVista mesh with ``point_data["ndf"]``.

    Returns:
        np.ndarray: Integer DOF count per mesh point.
    """
    ndf = np.asarray(mesh.point_data["ndf"]).astype(np.int64)
    ghost = ndf >= 1000
    if ghost.any():
        ndf[ghost] = [GhostNodeElement.resolve_ndf(int(value)) for value in ndf[ghost]]
    return ndf


def element_cells(model: "Model") -> np.ndarray:
    """Return which cells of the assembled mesh are elements of the model file.

    Ghost-node cells, such as those owning the floor-mass nodes of a building,
    hold nodes but are not elements, and embedded-node cells are written as
    constraints: both use up element tags, as in the Tcl export, yet the model
    file has no elements of those tags.

    Args:
        model: Femora Model instance with an assembled mesh.

    Returns:
        np.ndarray: Boolean mask over the mesh cells, True for elements.
    """
    definitions = np.asarray(model.assembled_mesh.cell_data["ElementTag"])
    ghosts = [
        tag
        for tag in np.unique(definitions)
        if isinstance(model.element.get(int(tag)), (GhostNodeElement, ASDEmbeddedNodeElement3D))
    ]
    return ~np.isin(definitions, ghosts)


def _generator() -> str:
    """Return the name and version of the program writing the file.

    Returns:
        str: ``"femora <version>"``, or ``"femora"`` when the installed
        version cannot be determined.
    """
    try:
        return f"femora {metadata.version('femora')}"
    except metadata.PackageNotFoundError:
        return "femora"


def _write_elements(
    model: "Model", out: ModelFile, node_tags: np.ndarray, element_tags: np.ndarray
) -> None:
    """Write one ``/elements/<index>`` group per Femora element definition.

    Ghost-node and embedded-node definitions write no group: their cells are
    not elements. An embedded-node contact group also holds each element's
    contact normal, from its constrained node.

    Args:
        model: Femora Model instance with an assembled mesh.
        out: Root group of the model file.
        node_tags: Node tag of every mesh point.
        element_tags: Element tag of every mesh cell.

    Raises:
        ValueError: If the cells of one element definition differ in their
            number of nodes.
    """
    mesh = model.assembled_mesh
    definitions = np.asarray(mesh.cell_data["ElementTag"])
    offsets = np.asarray(mesh.offset)
    connectivity = np.asarray(mesh.cell_connectivity)
    elements = element_cells(model)
    for index, definition in enumerate(np.unique(definitions[elements])):
        cells = np.flatnonzero(definitions == definition)
        sizes = offsets[cells + 1] - offsets[cells]
        if np.any(sizes != sizes[0]):
            raise ValueError(
                f"The cells of element definition {definition} differ in their number of nodes"
            )
        points = connectivity[offsets[cells][:, None] + np.arange(sizes[0])]
        group = out.group(f"elements/{index:06d}", femora_tag=int(definition))
        component = model.element.get(int(definition))
        export_component(component, group)
        group.dataset("tags", element_tags[cells], "int32")
        group.dataset("connectivity", node_tags[points], "int32")
        if isinstance(component, EmbeddedNodeContact3D):
            normals = [component.orientation(int(node)) for node in node_tags[points][:, 0]]
            group.dataset("orient", normals, "float64")


def _write_mass(mesh: Any, out: ModelFile, node_tags: np.ndarray, ndf: np.ndarray) -> None:
    """Write the nodal masses as ``/mass`` rows, one per nonzero DOF.

    A node is written when the absolute sum of its masses exceeds ``1e-6``, as
    in the Tcl export. Nothing is written when no node has mass.

    Args:
        mesh: Assembled PyVista mesh, optionally with ``point_data["Mass"]``.
        out: Root group of the model file.
        node_tags: Node tag of every mesh point.
        ndf: Number of DOFs of every mesh point.
    """
    if "Mass" not in mesh.point_data:
        return
    mass = np.asarray(mesh.point_data["Mass"], dtype=np.float64)
    nodes: List[int] = []
    dofs: List[int] = []
    values: List[float] = []
    for point in range(mass.shape[0]):
        row = mass[point, : ndf[point]]
        if np.abs(row).sum() <= 1e-6:
            continue
        for dof in np.flatnonzero(row):
            nodes.append(int(node_tags[point]))
            dofs.append(int(dof) + 1)
            values.append(float(row[dof]))
    if nodes:
        group = out.group("mass")
        group.dataset("node", nodes, "int32")
        group.dataset("dof", dofs, "int32")
        group.dataset("value", values, "float64")


def _write_constraints(
    model: "Model", out: ModelFile, node_tags: np.ndarray, coordinates: np.ndarray, ndf: np.ndarray
) -> None:
    """Write the fixed DOFs and the multi-point constraints.

    A DOF fixed by several constraints is written once, as OpenSees keeps only
    the first constraint on a DOF. Equal-DOF ties and rigid links are written
    as rows, and each rigid diaphragm as a group
    ``/constraints/mp/rigid_diaphragm/<index>``, in the order of the
    constraints. Embedded-node cells, which embedded-node interfaces add to the
    mesh, are written as rows of ``/constraints/mp/embedded_node`` in element
    tag order, each node tied to the tetrahedron of its four retained nodes.

    Args:
        model: Femora Model instance with an assembled mesh.
        out: Root group of the model file.
        node_tags: Node tag of every mesh point.
        coordinates: Coordinates of every mesh point.
        ndf: Number of DOFs of every mesh point.

    Raises:
        NotImplementedError: If a constraint has no model-file form yet.
    """
    fixed: List[tuple] = []
    seen = set()
    for constraint in model.constraint.sp:
        for row in _constraint_rows(constraint, "fixed_dofs", node_tags, coordinates, ndf):
            if row not in seen:
                seen.add(row)
                fixed.append(row)
    if fixed:
        group = out.group("constraints/sp/fix")
        group.dataset("node", [row[0] for row in fixed], "int32")
        group.dataset("dof", [row[1] for row in fixed], "int32")

    tied: List[tuple] = []
    links: List[tuple] = []
    diaphragms = 0
    for constraint in model.constraint.mp:
        if isinstance(constraint, EqualDOF):
            tied.extend(constraint.tied_dofs())
        elif isinstance(constraint, RigidLink):
            links.extend(constraint.linked_nodes())
        elif isinstance(constraint, RigidDiaphragm):
            constraint.export(out.group(f"constraints/mp/rigid_diaphragm/{diaphragms:06d}"))
            diaphragms += 1
        else:
            raise unsupported(constraint)
    if tied:
        group = out.group("constraints/mp/equal_dof")
        group.dataset("retained", [row[0] for row in tied], "int32")
        group.dataset("constrained", [row[1] for row in tied], "int32")
        group.dataset("dof", [row[2] for row in tied], "int32")
    if links:
        group = out.group("constraints/mp/rigid_link")
        group.dataset("master", [row[0] for row in links], "int32")
        group.dataset("slave", [row[1] for row in links], "int32")
        group.dataset("type", [row[2] for row in links], "int32")

    mesh = model.assembled_mesh
    definitions = np.asarray(mesh.cell_data["ElementTag"])
    offsets = np.asarray(mesh.offset)
    connectivity = np.asarray(mesh.cell_connectivity)
    embedded = []
    for cell, definition in enumerate(definitions):
        element = model.element.get(int(definition))
        if isinstance(element, ASDEmbeddedNodeElement3D):
            points = connectivity[offsets[cell]:offsets[cell + 1]]
            embedded.append(element.embedded_node(node_tags[points].tolist()))
    if embedded:
        group = out.group("constraints/mp/embedded_node")
        group.dataset("node", [row[0] for row in embedded], "int32")
        group.dataset("host", [-1] * len(embedded), "int32")
        group.dataset("rot", [row[1] for row in embedded], "int32")
        group.dataset("corners", [row[2] for row in embedded], "int32")


def _constraint_rows(constraint: Any, method: str, *args: Any) -> List[tuple]:
    """Return the model-file rows of one constraint.

    Args:
        constraint: SP constraint.
        method: Name of the constraint's row method, ``"fixed_dofs"``.
        *args: Arguments passed to that method.

    Returns:
        list[tuple]: The constraint's rows.

    Raises:
        NotImplementedError: If the constraint has no such method.
    """
    rows = getattr(constraint, method, None)
    if rows is None:
        raise unsupported(constraint)
    return rows(*args)


def _write_interfaces(model: "Model", out: ModelFile) -> None:
    """Write the model's interfaces, in the order they were created.

    Each embedded beam-solid interface goes to ``/interfaces/piles/<index>``.
    Embedded-node interfaces write nothing here: the nodes they tie are
    written with the constraints.

    Args:
        model: Femora Model instance with an assembled mesh.
        out: Root group of the model file.

    Raises:
        NotImplementedError: If an interface is of another type.
    """
    count = 0
    for interface in model.interface.get_all().values():
        if isinstance(interface, EmbeddedNodeInterface):
            continue
        if not isinstance(interface, EmbeddedBeamSolidInterface):
            raise unsupported(interface)
        interface.export(out.group(f"interfaces/piles/{count:06d}"))
        count += 1


def _write_damping(model: "Model", out: ModelFile, element_tags: np.ndarray) -> None:
    """Write the damping of every element region, in region-tag order.

    Rayleigh damping, frequency Rayleigh damping included, goes to
    ``/damping/rayleigh/<index>`` and uniform damping to
    ``/damping/uniform/<index>``, each with the region's elements. A region
    without damping or without elements (ghost-node cells are not elements),
    a uniform damping with a ratio of 0 (it damps nothing), and the global
    region (which the Tcl export also leaves out), write nothing.

    Args:
        model: Femora Model instance with an assembled mesh.
        out: Root group of the model file.
        element_tags: Element tag of every mesh cell.

    Raises:
        ValueError: If a node region appears in the mesh.
        NotImplementedError: If a damped region excludes its nodes
            (``element_only``), or if its damping is neither Rayleigh nor
            uniform damping.
    """
    regions = np.asarray(model.assembled_mesh.cell_data["Region"])
    elements = element_cells(model)
    counts = {"rayleigh": 0, "uniform": 0}
    for region_tag in np.unique(regions):
        region = model.region.get(int(region_tag))
        if region.get_type().lower() == "noderegion":
            raise ValueError(f"Region {region_tag} is of type NodeRegion, which is not supported yet")
        damping = region.damping
        members = element_tags[(regions == region_tag) & elements]
        if damping is None or region.get_type() == "GlobalRegion" or not len(members):
            continue
        if isinstance(damping, UniformDamping) and damping.dampingRatio == 0.0:
            continue
        if getattr(region, "element_only", False):
            raise NotImplementedError(
                f"Region {region_tag} damps its elements only (-eleOnly), which the FemoraX model file "
                "cannot express yet"
            )
        if isinstance(damping, RayleighDamping):
            kind = "rayleigh"
        elif isinstance(damping, UniformDamping):
            kind = "uniform"
        else:
            raise unsupported(damping)
        group = out.group(
            f"damping/{kind}/{counts[kind]:06d}",
            femora_tag=int(region_tag),
            femora_name=region.user_name,
        )
        damping.export(group)
        group.dataset("elements", members, "int32")
        if kind == "rayleigh" and region.additional_nodes:
            nodes = region.rayleigh_nodes(model.get_start_node_tag(), model.assembled_mesh.n_points)
            group.dataset("nodes", nodes, "int32")
        counts[kind] += 1


def _write_process(model: "Model", out: ModelFile) -> None:
    """Write the process steps, and the patterns and recorders they activate.

    Patterns and recorders take effect only through process steps, as in the
    Tcl export, so only those named by a step are written. A recorder is named
    by its tag. Each step is a group ``/process/<index>`` labelled with the
    step's description; ``/process`` is written even without steps. A
    ``remove_recorders`` action with no analysis after it is left out:
    FemoraX's recorders stop when the run ends, so it changes nothing.

    Args:
        model: Femora Model instance.
        out: Root group of the model file.

    Raises:
        NotImplementedError: If a step is a constraint, or a component of a step
            has no model-file export.
    """
    steps = [(step["component"], step["description"]) for step in model.process]
    components = [
        component() if isinstance(component, weakref.ref) else component for component, _ in steps
    ]
    out.group("process")
    written = set()
    count = 0
    for index, component in enumerate(components):
        if isinstance(component, RemoveRecordersAction) and not any(
            isinstance(later, (Analysis, GravityStage, StaticStage, DynamicStage))
            for later in components[index + 1 :]
        ):
            continue
        group = out.group(f"process/{count:06d}", label=steps[index][1] or None)
        count += 1
        if isinstance(component, Analysis):
            component.export(group)
        elif isinstance(component, Pattern):
            group.attributes(kind="pattern", tag=component.tag)
            if id(component) not in written:
                export_component(component, out.group(f"patterns/{component.tag}"))
        elif isinstance(component, Recorder):
            group.attributes(kind="recorder", name=str(component.tag))
            if id(component) not in written:
                export_component(component, out.group(f"recorders/{component.tag}"))
        elif isinstance(component, Action):
            export_component(component, group)
        else:
            raise NotImplementedError(
                f"Process step {index} ({type(component).__name__}): constraints added as process "
                "steps cannot be exported to a FemoraX model file yet"
            )
        written.add(id(component))
