# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable, List, Optional, Sequence, Union

import numpy as np

from femora.core.action_base import Action

if TYPE_CHECKING:
    from femora.core.meshpart_base import MeshPart
    from femora.core.model import Model
    from femora.io.model_file import ModelFileGroup

MeshPartReference = Union[str, int, "MeshPart"]


class _ElementSetAction(Action):
    """Shared part of the activation actions: a set of elements of the model.

    The elements are the union of the element cells of the named mesh parts and
    the element tags given, resolved when the model is exported, since element
    tags exist only once the mesh is assembled.
    """

    _kind = ""

    def __init__(
        self,
        mesh_maker: "Model",
        meshparts: Optional[Union[MeshPartReference, Sequence[MeshPartReference]]] = None,
        elements: Optional[Iterable[int]] = None,
    ) -> None:
        """Store the mesh parts and element tags of the action.

        Args:
            mesh_maker: The parent Model instance.
            meshparts: Mesh parts by object, name or tag, or a sequence of them.
            elements: Element tags.

        Raises:
            ValueError: If neither mesh parts nor elements are given, or a mesh
                part is not registered in the model.
            TypeError: If an element tag is not an integer.
        """
        self._mesh_maker = mesh_maker
        if meshparts is None:
            parts: List[MeshPartReference] = []
        elif isinstance(meshparts, (str, int)) or not isinstance(meshparts, Sequence):
            parts = [meshparts]
        else:
            parts = list(meshparts)
        self._meshparts = []
        for item in parts:
            part = mesh_maker.meshpart.resolve(item)
            if part is None:
                raise ValueError(f"Mesh part {item!r} is not registered in the model")
            self._meshparts.append(part)
        self._elements = []
        for tag in elements or []:
            if isinstance(tag, bool) or not isinstance(tag, (int, np.integer)):
                raise TypeError(f"Element tags must be integers, got {tag!r}")
            self._elements.append(int(tag))
        if not self._meshparts and not self._elements:
            raise ValueError(f"The {self._kind} action needs mesh parts or element tags")

    @property
    def meshparts(self) -> List["MeshPart"]:
        """Mesh parts named by the action, in the order given."""
        return list(self._meshparts)

    def element_tags(self) -> List[int]:
        """Resolve the action's elements in the assembled model.

        Returns:
            Sorted element tags: the element cells of the mesh parts, with the
            element tags given. Ghost-node and embedded-node cells are not
            elements and are left out.

        Raises:
            ValueError: If the model has no assembled mesh, a mesh part has no
                element cells, or a tag given is not an element of the model.
        """
        from femora.io.export_model import element_cells

        model = self._mesh_maker
        mesh = model.assembled_mesh
        if mesh is None:
            raise ValueError(f"The {self._kind} action needs an assembled mesh")
        start = int(model.get_start_ele_tag())
        is_element = element_cells(model)
        tags = set()
        if self._meshparts:
            cell_part = np.asarray(mesh.cell_data["MeshPartTag_celldata"]).astype(np.int64)
            for part in self._meshparts:
                cells = np.flatnonzero((cell_part == int(part.tag)) & is_element)
                if cells.size == 0:
                    raise ValueError(f"Mesh part '{part.user_name}' has no element cells in the assembled mesh")
                tags.update(int(cell) + start for cell in cells)
        for tag in self._elements:
            cell = tag - start
            if not 0 <= cell < mesh.n_cells or not is_element[cell]:
                raise ValueError(f"Element {tag} is not an element of the assembled model")
            tags.add(tag)
        return sorted(tags)

    def to_tcl(self) -> str:
        """Refuse the OpenSees export, which has no form for this action yet.

        Raises:
            NotImplementedError: Always: activation runs in FemoraX only for now;
                export the model with ``model.export``.
        """
        raise NotImplementedError(
            f"The {self._kind} action has no OpenSees form yet: export the model for FemoraX with model.export(path)"
        )

    def export(self, out: "ModelFileGroup") -> None:
        """Write this action as a step of a FemoraX model file's process.

        Args:
            out: Group ``/process/<index>`` of the model file.
        """
        out.attributes(kind=self._kind)
        out.dataset("elements", self.element_tags(), "int32")


class ActivateAction(_ElementSetAction):
    """Activate parts of the model at a point of its process (FemoraX only).

    The elements named are inactive from the start of the analysis until this
    step, unless a deactivate step names them first; every other element starts
    active. Activation is stress-free: an element's starting shape is the current
    deformed shape of its nodes, its material starts from its initial state, and
    its mass, weight and damping switch on. Nodes that no active element uses are
    frozen until an element using them is activated. Ties to elements activated
    later are held while either side is inactive and connect without force.

    Tcl form:
        None yet: ``to_tcl`` raises ``NotImplementedError``. The FemoraX model
        file's form is a process step of kind ``activate``.

    Example:
        ```python
        from femora.core.model import Model

        model = Model()
        action = model.actions.activate(elements=[101, 102])
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": True,
        "members": ["__init__", "element_tags"],
    }

    _kind = "activate"


class DeactivateAction(_ElementSetAction):
    """Deactivate parts of the model at a point of its process (FemoraX only).

    The elements named stop contributing force, mass, weight and damping, so the
    forces they carried are released onto what remains (an excavation unloads
    its walls). Activated again later, an element starts afresh, stress-free
    from that moment.

    Tcl form:
        None yet: ``to_tcl`` raises ``NotImplementedError``. The FemoraX model
        file's form is a process step of kind ``deactivate``.

    Example:
        ```python
        from femora.core.model import Model

        model = Model()
        action = model.actions.deactivate(elements=[101, 102])
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": True,
        "members": ["__init__", "element_tags"],
    }

    _kind = "deactivate"
