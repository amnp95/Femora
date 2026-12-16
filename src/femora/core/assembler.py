# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

from __future__ import annotations

from typing import TYPE_CHECKING, Callable, List, Optional, Dict, Any

if TYPE_CHECKING:
    from femora.core.model import Model
import numpy as np
import pyvista as pv
import logging
import sys
import time
from scipy.spatial import cKDTree

from femora.core.meshpart_base import MeshPart
from femora.components.partitioner.partitioner import PartitionerRegistry
from femora.core.element_base import Element
from femora.core.material_base import Material
from femora.core.event_bus import FemoraEvent
from femora.utils.progress import Progress
from femora.constants import FEMORA_MAX_NDF


class Assembler:
    """
    Combine and partition model mesh parts through ``model.assembler``.

    First create sections from registered mesh-part names. Section creation
    builds a section mesh immediately. Then ``assemble`` combines those section
    meshes, applies model lifecycle operations, and stores the final mesh on
    ``model.assembled_mesh``. It does not export Tcl or run OpenSees.

    Assembly sections are mesh/partition groups, not structural cross sections
    from ``model.section``. Partitions describe the solver decomposition, not
    a scheduler allocation or an automatic MPI launch.

    Example:
        ```python
        from femora import Model

        model = Model()
        soil = model.material.nd.elastic_isotropic(user_name="soil", E=1e5, nu=0.3, rho=1.8)
        brick = model.element.brick.std(ndof=3, material=soil)
        model.meshpart.volume.uniform_rectangular_grid(
            user_name="soil_block", element=brick,
            x_min=0, x_max=4, y_min=0, y_max=4, z_min=-4, z_max=0,
            nx=2, ny=2, nz=2,
        )
        section = model.assembler.create_section(meshparts=["soil_block"], num_partitions=1)
        model.assembler.assemble(progress_callback=lambda *_: None)
        assert model.assembled_mesh is not None
        assert model.assembler.get(section.tag) is section
        ```

    Warning:
        Point merging changes connectivity. Keep nodes distinct when interfaces
        are intended to connect independent components. Reassembly replaces the
        final mesh and is not transactional: a failure can leave no valid final mesh.
    """

    __doc_controls__ = {
        "summary": True,
        "members": [
            "create_section",
            "get",
            "get_all",
            "remove",
            "clear",
            "assemble",
            "get_mesh",
            "get_num_cells",
            "get_num_points",
            "delete_assembled_mesh",
            "reset",
            "plot",
        ],
    }

    def __init__(self, mesh_maker: "Model | None" = None) -> None:
        from femora.core.model import Model as ModelClass

        if mesh_maker is not None and not isinstance(mesh_maker, ModelClass):
            raise TypeError("mesh_maker must be a Model instance")
        self._mesh_maker = mesh_maker
        self._assembly_sections: Dict[int, "AssemblySection"] = {}

    def _require_mesh_maker(self):
        if self._mesh_maker is None:
            raise RuntimeError("Assembler is not bound to a Model")
        return self._mesh_maker

    def _model_assembled_mesh(self):
        if self._mesh_maker is None:
            return None
        return self._mesh_maker.assembled_mesh

    def _emit_model_event(self, event: FemoraEvent, **payload) -> None:
        if self._mesh_maker is None:
            raise RuntimeError("Assembler is not bound to a Model")
        self._mesh_maker.events.emit(event, **payload)

    def _print_assembly_start_banner(self) -> None:
        """Print a compact start banner before assembly progress begins."""
        BLUE = "\033[94m"
        BOLD = "\033[1m"
        RESET = "\033[0m"
        border = "=" * 70
        logo = (
            "______                         \n"
            "|  ___|                        \n"
            "| |_ ___ _ __ ___   ___  _ __ __ _ \n"
            "|  _/ _ \\ '_ ` _ \\ / _ \\| '__/ _` |\n"
            "| ||  __/ | | | | | (_) | | | (_| |\n"
            "\\_| \\___|_| |_| |_|\\___/|_|  \\__,_|\n"
        )
        message = (
            f"\n{BLUE}{border}{RESET}\n"
            f"{BOLD}{logo}{RESET}"
            f"\n{BOLD}Starting assembly{RESET}\n"
            f"Building the assembled Femora model mesh and runtime state."
        )
        print(message)

    def _print_assembly_complete_banner(self) -> None:
        """Print a compact completion banner after assembly summary."""
        BLUE = "\033[94m"
        BOLD = "\033[1m"
        RESET = "\033[0m"
        border = "=" * 70
        message = f"Femora assembly finished successfully.\n" f"{BLUE}{border}{RESET}\n"
        print(message)

    def create_section(
        self,
        meshparts: List[str],
        num_partitions: int = 1,
        partition_algorithm: str = "kd-tree",
        partitioner: Optional[str] = None,
        merge_points: bool = True,
        merge_in_final: bool = True,
        mass_merging: str = "sum",
        tolerance: float = 1e-5,
        *,
        progress_callback: Callable[..., None] | None = None,
    ) -> "AssemblySection":
        """
        Create an AssemblySection directly through the Assembler.

        This method creates a new AssemblySection from the specified mesh parts and
        automatically registers it with the Assembler. It handles initialization of
        the section, assigns a unique tag, and returns the created section.

        Args:
            meshparts (List[str]): List of mesh part names to be assembled. These must be
                                  names of previously created MeshPart instances.
            num_partitions (int, optional): Number of partitions for parallel processing.
                                          For kd-tree, will be rounded to next power of 2.
                                          Defaults to 1 (no partitioning).
            partition_algorithm (str, optional): Backward-compatible name for the mesh partitioner.
                                               Prefer using ``partitioner``.
                                               Defaults to "kd-tree".
            partitioner (str, optional): Mesh partitioner name (Femora terminology), e.g. "kd-tree",
                                         "morton", "geometric".
                                         If provided, it overrides ``partition_algorithm``.
            merge_points (bool, optional): Whether to merge points that are within a
                                           tolerance distance when assembling mesh parts.
                                           Defaults to True.
            merge_in_final (bool, optional): If True, this section's points may be merged during
                                           the *final* assembler.assemble(...)
                                           merge pass (when merge_points=True). If False, this
                                           section is excluded from final point merging.
                                           Defaults to True.
            mass_merging (str, optional): Method for merging mass properties of mesh parts.
                                           Defaults to "sum". Options are "sum" or "average".
                                           if "sum", the mass is summed across all merged points.
                                           if "average", the mass is averaged across merged points.
            tolerance (float, optional): Spatial tolerance used when merging points within this
                                           assembly section. Defaults to 1e-5.
            progress_callback: Optional section-construction progress callback.

        Returns:
            AssemblySection: The newly created and registered assembly section

        Raises:
            ValueError: If any of the specified mesh parts don't exist or if the
                      partition algorithm is invalid
        """

        if partitioner is not None:
            partition_algorithm = partitioner

        if self._mesh_maker is None:
            raise RuntimeError("Assembler is not bound to a Model")

        # Create the AssemblySection
        assembly_section = AssemblySection(
            meshpart_manager=self._mesh_maker.meshpart,
            meshparts=meshparts,
            num_partitions=num_partitions,
            partition_algorithm=partition_algorithm,
            merge_points=merge_points,
            merge_in_final=merge_in_final,
            mass_merging=mass_merging,
            tolerance=tolerance,
            progress_callback=progress_callback,
        )
        self._add_assembly_section(assembly_section)

        return assembly_section

    def get(self, tag: int) -> "AssemblySection":
        """Return the registered assembly section for an exact tag.

        Args:
            tag (int): Current section registry key.

        Raises:
            KeyError: No section has that tag. Unlike some component managers,
                this lookup does not return None for missing entries.
        """
        return self._assembly_sections[tag]

    def get_all(self) -> Dict[int, "AssemblySection"]:
        """Return a copy of all assembly sections keyed by tag."""
        return self._assembly_sections.copy()

    def remove(self, tag: int) -> None:
        """Remove an assembly section and retag the remaining sections.

        Args:
            tag (int): Current section key; an absent key raises KeyError.

        Source mesh parts are not removed. The current final mesh is not
        automatically rebuilt, so assemble again before export.
        """
        _ = self.get(tag)
        del self._assembly_sections[tag]
        self._retag_sections()

    def clear(self) -> None:
        """Empty the section registry, retaining the current final mesh.

        Source mesh parts remain registered. Use ``reset()`` to clear both
        sections and the final mesh; this method alone does not prevent use of
        a previously assembled mesh.
        """
        self._assembly_sections.clear()

    def _add_assembly_section(self, assembly_section: "AssemblySection") -> int:
        """
        Register an AssemblySection on this assembler and assign its tag.

        Called by ``create_section(...)`` after the section mesh is built.
        The assembler owns section registry lifecycle; sections do not register
        themselves.

        Args:
            assembly_section (AssemblySection): The AssemblySection to add

        Returns:
            int: Unique tag assigned to the added assembly section
        """
        # Find the first available tag starting from 1
        tag = 1
        while tag in self._assembly_sections:
            tag += 1

        # Store the assembly section with its tag
        self._assembly_sections[tag] = assembly_section
        assembly_section._tag = tag

        return tag

    def _retag_sections(self):
        """
        Retag all assembly sections to ensure continuous numbering from 1.

        This internal method is called after removing a section to ensure that
        the remaining sections have sequential tags starting from 1. It creates
        a new dictionary with updated tags and updates each section's internal tag.
        """
        # Sort sections by their current tags
        sorted_sections = sorted(self._assembly_sections.items(), key=lambda x: x[0])

        # Create a new dictionary with retagged sections
        new_assembly_sections = {}
        for new_tag, (_, section) in enumerate(sorted_sections, 1):
            new_assembly_sections[new_tag] = section
            section._tag = new_tag  # Update the section's tag

        # Replace the old dictionary with the new one
        self._assembly_sections = new_assembly_sections

    @staticmethod
    def _snap_points(points: np.ndarray, tol: float = 1e-5) -> np.ndarray:
        """
        Snap points within tolerance to the first representative point
        using KDTree.
        """
        points = np.ascontiguousarray(points)
        tree = cKDTree(points)
        groups = tree.query_ball_tree(tree, tol)

        visited = np.zeros(len(points), dtype=bool)
        snapped = points.copy()

        for i in range(len(points)):
            if visited[i]:
                continue
            cluster = np.asarray(groups[i], dtype=np.intp)
            rep = points[i]  # pick the first point
            snapped[cluster] = rep
            visited[cluster] = True

        return snapped

    def get_num_cells(self) -> int:
        """
        return the total number of cells in the assembled mesh

        Returns:
            count (int): Assembled cell count, or -1 if no final mesh exists.
        """
        assembled = self._model_assembled_mesh()
        if assembled is None:
            return -1
        return assembled.n_cells

    def get_num_points(self) -> int:
        """
        return the total number of points in the assembled mesh

        Returns:
            count (int): Assembled point count, or -1 if no final mesh exists.
        """
        assembled = self._model_assembled_mesh()
        if assembled is None:
            return -1
        return assembled.n_points

    def assemble(
        self,
        merge_points: bool = True,
        mass_merging: str = "sum",
        tolerance: float = 1e-5,
        *,
        progress_callback: Callable[..., None] | None = None,
    ) -> None:
        """
        Assemble all registered AssemblySections into a single unified mesh.

        This method combines all assembly sections into a single PyVista
        UnstructuredGrid. It preserves important mesh data like element tags,
        material tags, and region information. It also handles partitioning by
        correctly updating the Core cell data to maintain distinct partition ids.

        Args:
            merge_points (bool, optional): Whether to merge points during assembly.
                                         If True, points within a small tolerance will
                                         be combined, creating a continuous mesh.
                                         If False, all points are preserved.
                                         Defaults to True.
            mass_merging (str): Mass combination policy for merged nodes,
                ``sum`` or ``average``. Choose consistently with how source
                nodal masses represent shared physical contributions.
            tolerance (float): Point-merging tolerance in model length units.
            progress_callback (Callable | None): Receives progress value and
                message. None uses Femora's default progress display.

        Returns:
            result (None): The result is stored on ``model.assembled_mesh``;
                this method does not return the grid.

        Raises:
            ValueError: If no assembly sections have been created
            Exception: If any error occurs during the assembly process
        """

        mesh_maker = self._require_mesh_maker()
        assembly_started_at = time.perf_counter()
        if mesh_maker.assembled_mesh is not None:
            mesh_maker.assembled_mesh = None

        if not self._assembly_sections:
            raise ValueError("No assembly sections have been created")

        self._print_assembly_start_banner()

        # Progress setup
        if progress_callback is None:
            progress_callback = lambda v, msg="": Progress.callback(v, msg, desc="Assembling")

        progress_callback(0, "initialising")

        # Notify subscribers that assembly is starting
        self._emit_model_event(FemoraEvent.PRE_ASSEMBLE)

        sorted_sections = sorted(self._assembly_sections.items(), key=lambda x: x[0])

        first_section = sorted_sections[0][1]
        first_mesh = first_section.mesh
        # assert first_mesh is not None, "AssemblySection mesh is None"
        if first_mesh is None:
            raise ValueError(
                "There is no mesh to assemble. Please create an AssemblySection first."
            )

        mesh_maker.assembled_mesh = pv.MultiBlock()
        first_block = first_mesh.copy()
        first_block.point_data["MergeInFinal"] = np.full(
            first_block.n_points,
            1 if getattr(first_section, "merge_in_final", True) else 0,
            dtype=np.uint8,
        )
        mesh_maker.assembled_mesh.append(first_block)
        progress_callback(1 / len(sorted_sections) * 70, f"merged section 1/{len(sorted_sections)}")
        num_partitions = first_section.num_partitions

        try:
            for idx, (tag, section) in enumerate(sorted_sections[1:], start=2):
                second_mesh = section.mesh.copy()  # type: ignore[attr-defined]
                second_mesh.cell_data["Core"] = second_mesh.cell_data["Core"] + num_partitions
                num_partitions = num_partitions + section.num_partitions
                second_mesh.point_data["MergeInFinal"] = np.full(
                    second_mesh.n_points,
                    1 if getattr(section, "merge_in_final", True) else 0,
                    dtype=np.uint8,
                )
                mesh_maker.assembled_mesh.append(second_mesh)
                perc = idx / len(sorted_sections) * 70
                progress_callback(perc, f"merged section {idx}/{len(sorted_sections)}")
            mesh_maker.assembled_mesh = mesh_maker.assembled_mesh.combine(
                merge_points=False,
                tolerance=1e-5,
            )
            if merge_points:
                number_of_points_before_cleaning = mesh_maker.assembled_mesh.n_points

                # snap points within tolerance
                mesh_maker.assembled_mesh.points = self._snap_points(
                    mesh_maker.assembled_mesh.points, tolerance
                )

                # Build a per-point merge key so some sections can be excluded from
                # the final merge pass.
                if "MergeInFinal" in mesh_maker.assembled_mesh.point_data:
                    participate = np.asarray(
                        mesh_maker.assembled_mesh.point_data["MergeInFinal"],
                        dtype=np.uint8,
                    )
                else:
                    participate = np.ones(mesh_maker.assembled_mesh.n_points, dtype=np.uint8)

                ndf = np.asarray(mesh_maker.assembled_mesh.point_data["ndf"], dtype=np.int64)
                merge_key = ndf.copy()
                excluded = participate == 0
                if np.any(excluded):
                    excluded_idx = np.nonzero(excluded)[0].astype(np.int64, copy=False)
                    merge_key[excluded] = -(excluded_idx + 1)
                mesh_maker.assembled_mesh.point_data["FinalMergeKey"] = merge_key

                mass = mesh_maker.assembled_mesh.point_data["Mass"]
                mesh_maker.assembled_mesh = mesh_maker.assembled_mesh.clean(
                    tolerance=tolerance,
                    remove_unused_points=False,
                    produce_merge_map=True,
                    average_point_data=True,
                    merging_array_name="FinalMergeKey",
                    progress_bar=False,
                )
                # make the ndf array uint16
                mesh_maker.assembled_mesh.point_data["ndf"] = mesh_maker.assembled_mesh.point_data[
                    "ndf"
                ].astype(np.uint16)
                # make the MeshPartTag_pointdata array uint16
                mesh_maker.assembled_mesh.point_data["MeshPartTag_pointdata"] = (
                    mesh_maker.assembled_mesh.point_data["MeshPartTag_pointdata"].astype(np.uint16)
                )

                number_of_points_after_cleaning = mesh_maker.assembled_mesh.n_points

                if mass_merging == "sum":
                    if number_of_points_before_cleaning != number_of_points_after_cleaning:
                        Mass = np.zeros(
                            (number_of_points_after_cleaning, FEMORA_MAX_NDF), dtype=np.float32
                        )
                        for i in range(
                            mesh_maker.assembled_mesh.field_data["PointMergeMap"].shape[0]
                        ):
                            Mass[
                                mesh_maker.assembled_mesh.field_data["PointMergeMap"][i], :
                            ] += mass[i, :]

                        mesh_maker.assembled_mesh.point_data["Mass"] = Mass

                del mesh_maker.assembled_mesh.field_data["PointMergeMap"]

        except Exception as e:
            raise e

        # Notify any subscribers that the mesh has been assembled and partitioned
        progress_callback(70, "post-assemble")
        self._emit_model_event(FemoraEvent.POST_ASSEMBLE, assembled_mesh=mesh_maker.assembled_mesh)
        progress_callback(90, "resolving core conflicts")
        self._emit_model_event(
            FemoraEvent.RESOLVE_CORE_CONFLICTS, assembled_mesh=mesh_maker.assembled_mesh
        )

        progress_callback(100, "done")
        self._announce_assembly(elapsed_seconds=time.perf_counter() - assembly_started_at)
        self._print_assembly_complete_banner()

    def delete_assembled_mesh(self) -> None:
        """
        Delete the assembled mesh.

        Releases memory by deleting the assembled mesh, if it exists.
        This is useful when you want to clear resources or prepare for
        a new assembly operation without affecting the assembly sections.
        """
        if self._mesh_maker is not None:
            self._mesh_maker.assembled_mesh = None

    def plot(
        self,
        color=None,
        style=None,
        scalars=None,
        clim=None,
        show_edges=None,
        edge_color=None,
        point_size=None,
        line_width=None,
        opacity=None,
        flip_scalars=False,
        lighting=None,
        n_colors=256,
        interpolate_before_map=None,
        cmap=None,
        label=None,
        reset_camera=None,
        scalar_bar_args=None,
        show_scalar_bar=None,
        multi_colors=False,
        name=None,
        texture=None,
        render_points_as_spheres=None,
        render_lines_as_tubes=None,
        smooth_shading=None,
        split_sharp_edges=None,
        ambient=None,
        diffuse=None,
        specular=None,
        specular_power=None,
        nan_color=None,
        nan_opacity=1.0,
        culling=None,
        rgb=None,
        categories=False,
        silhouette=None,
        use_transparency=False,
        below_color=None,
        above_color=None,
        annotations=None,
        pickable=True,
        preference="point",
        log_scale=False,
        pbr=None,
        metallic=None,
        roughness=None,
        render=True,
        user_matrix=None,
        component=None,
        emissive=None,
        copy_mesh=False,
        backface_params=None,
        show_vertices=None,
        edge_opacity=None,
        add_axes=True,
        add_bounding_box=False,
        show_grid=False,
        explode=False,
        explode_factor=0.1,
        sperate_beams_solid=False,
        opacity_beams=1.0,
        opacity_solids=0.5,
        tube_radius=0.05,
        show_cells_by_type=False,
        cells_to_show: Optional[List[int]] = None,
        off_screen: bool = False,
        screenshot: Optional[str] = None,
        **kwargs,
    ) -> None:
        """
        Plot the assembled mesh using PyVista.

        This method visualizes the assembled mesh for the Assembler instance.
        It uses the PyVista plotting capabilities to render the mesh with
        all keyword arguments supported by `pyvista.Plotter.add_mesh` for customization.

        Parameters
        ----------
        color : str, sequence, or ColorLike, optional
            Solid color for the mesh. Accepts string, RGB list, or hex color string.
        style : str, optional
            Visualization style: 'surface', 'wireframe', 'points', or 'points_gaussian'.
        scalars : str or numpy.ndarray, optional
            Scalars used to color the mesh. String name or array.
        clim : sequence of float, optional
            Two-item color bar range for scalars. Example: [-1, 2].
        show_edges : bool, optional
            Show mesh edges. Not for wireframe style.
        edge_color : str, sequence, or ColorLike, optional
            Color for edges when show_edges=True.
        point_size : float, optional
            Size of points. Default is 5.0.
        line_width : float, optional
            Thickness of lines for wireframe/surface.
        opacity : float, str, or array_like, optional
            Opacity of the mesh. Float (0-1), string transfer function, or array.
        flip_scalars : bool, optional
            Flip direction of colormap.
        lighting : bool, optional
            Enable/disable view direction lighting.
        n_colors : int, optional
            Number of colors for scalars. Default is 256.
        interpolate_before_map : bool, optional
            Smoother scalars display. Default True.
        cmap : str, list, or LookupTable, optional
            Colormap for scalars. String name, list of colors, or LookupTable.
        label : str, optional
            Label for legend.
        reset_camera : bool, optional
            Reset camera after adding mesh.
        scalar_bar_args : dict, optional
            Arguments for scalar bar.
        show_scalar_bar : bool, optional
            Show/hide scalar bar.
        multi_colors : bool, str, cycler, or sequence, optional
            Color each block by a solid color for MultiBlock datasets.
        name : str, optional
            Name for the mesh/actor for updating.
        texture : pyvista.Texture or np.ndarray, optional
            Texture to apply if mesh has texture coordinates.
        render_points_as_spheres : bool, optional
            Render points as spheres.
        render_lines_as_tubes : bool, optional
            Show lines as tubes.
        smooth_shading : bool, optional
            Enable smooth shading (Phong algorithm).
        split_sharp_edges : bool, optional
            Split sharp edges >30 degrees for smooth shading.
        ambient : float, optional
            Ambient lighting coefficient (0-1).
        diffuse : float, optional
            Diffuse lighting coefficient. Default 1.0.
        specular : float, optional
            Specular lighting coefficient. Default 0.0.
        specular_power : float, optional
            Specular power (0.0-128.0).
        nan_color : str, sequence, or ColorLike, optional
            Color for NaN values in scalars.
        nan_opacity : float, optional
            Opacity for NaN values (0-1). Default 1.0.
        culling : str, optional
            Face culling: 'front' or 'back'.
        rgb : bool, optional
            Interpret scalars as RGB(A) colors.
        categories : bool, optional
            Use unique values in scalars as n_colors.
        silhouette : dict or bool, optional
            Plot silhouette highlight for mesh. Dict for properties.
        use_transparency : bool, optional
            Invert opacity mapping to transparency.
        below_color : str, sequence, or ColorLike, optional
            Color for values below scalars range.
        above_color : str, sequence, or ColorLike, optional
            Color for values above scalars range.
        annotations : dict, optional
            Annotations for scalar bar.
        pickable : bool, optional
            Set actor pickable.
        preference : str, optional
            Scalar mapping preference: 'point' or 'cell'.
        log_scale : bool, optional
            Use log scale for color mapping.
        pbr : bool, optional
            Enable physics-based rendering (PBR).
        metallic : float, optional
            Metallic value for PBR (0-1).
        roughness : float, optional
            Roughness for PBR (0-1).
        render : bool, optional
            Force render. Default True.
        user_matrix : np.ndarray or vtkMatrix4x4, optional
            Transformation matrix for actor.
        component : int, optional
            Component of vector-valued scalars to plot.
        emissive : bool, optional
            Treat points as emissive light sources (for 'points_gaussian').
        copy_mesh : bool, optional
            Copy mesh before adding. Default False.
        backface_params : dict or pyvista.Property, optional
            Backface rendering parameters.
        show_vertices : bool, optional
            Render external surface vertices. See vertex_* kwargs.
        edge_opacity : float, optional
            Edge opacity (0-1).
        explode : bool, optional
            Whether to explode blocks apart when style="explode".
        explode_factor : float, optional
            Factor to explode blocks apart when style="explode".
        sperate_beams_solid : bool, optional
            Whether to render beams and solids seperately.
        opacity_beams : float, optional
            Opacity of beams when sperate_beams_solid=True.
        opacity_solids : float, optional
            Opacity of solids when sperate_beams_solid=True.
        off_screen : bool, optional
            Render off-screen. Useful for servers without displays.
        screenshot : str, optional
            File path to save the screenshot.
        **kwargs : dict, optional
            Additional keyword arguments for PyVista add_mesh.

        Raises
        ------
        ValueError
            If no assembled mesh exists to plot.
        """
        assembled_mesh = self._model_assembled_mesh()
        if assembled_mesh is None:
            raise ValueError("No assembled mesh exists to plot")

        # remove the options that are not part of pyvista
        options = locals().copy()
        del options["self"]
        del options["show_cells_by_type"]
        del options["cells_to_show"]
        del options["tube_radius"]
        del options["kwargs"]
        del options["opacity_solids"]
        del options["opacity_beams"]
        del options["sperate_beams_solid"]
        del options["explode"]
        del options["explode_factor"]
        del options["add_axes"]
        del options["add_bounding_box"]
        del options["show_grid"]
        del options["off_screen"]
        del options["screenshot"]

        if show_cells_by_type:
            if cells_to_show is None:
                raise ValueError("cells_to_show must be provided when show_cells_by_type is True")
            mesh = assembled_mesh.copy()
            mesh = pv.UnstructuredGrid(mesh)
            mesh = mesh.extract_cells_by_type(cells_to_show)
            pl = pv.Plotter(off_screen=off_screen)
            pl.add_mesh(mesh, **options)
            if add_axes:
                pl.add_axes()
            if add_bounding_box:
                pl.add_bounding_box()
            if show_grid:
                pl.show_grid()
            pl.show(screenshot=screenshot)
            return

        # create a dict from all the inputs
        if sperate_beams_solid:
            mesh = assembled_mesh.copy()
            mesh = pv.UnstructuredGrid(mesh)
            beams = mesh.extract_cells_by_type([pv.CellType.LINE, pv.CellType.POLY_LINE])
            mesh_solids = mesh.extract_cells_by_type(
                [
                    pv.CellType.TETRA,
                    pv.CellType.HEXAHEDRON,
                    pv.CellType.QUAD,
                    pv.CellType.WEDGE,
                    pv.CellType.TRIANGLE,
                    pv.CellType.VOXEL,
                    pv.CellType.PIXEL,
                ]
            )

            pl = pv.Plotter(off_screen=off_screen)
            del options["opacity"]
            if beams.n_cells > 0:
                op = options.copy()
                op["show_edges"] = False
                op["line_width"] = tube_radius
                pl.add_mesh(
                    beams,
                    **op,
                    opacity=opacity_beams,
                )
                del op
            if mesh_solids.n_cells > 0:
                options["render_lines_as_tubes"] = False
                pl.add_mesh(mesh_solids, **options, opacity=opacity_solids)
            if add_axes:
                pl.add_axes()
            if add_bounding_box:
                pl.add_bounding_box()
            if show_grid:
                pl.show_grid()
            pl.show(screenshot=screenshot)
            return

        if scalars == "Core":
            scalars = None
            Mesh = assembled_mesh.copy()

            if explode:
                Mesh = Mesh.explode(factor=explode_factor)

            cores = Mesh.cell_data["Core"]
            mesh = pv.MultiBlock()
            for core in np.unique(cores):
                core_mesh = Mesh.extract_cells(cores == core)
                mesh.append(core_mesh)

            pl = pv.Plotter(off_screen=off_screen)
            pl.add_mesh(
                mesh,
                color=color,
                style=style,
                scalars=scalars,
                clim=clim,
                show_edges=show_edges,
                edge_color=edge_color,
                point_size=point_size,
                line_width=line_width,
                opacity=opacity,
                flip_scalars=flip_scalars,
                lighting=lighting,
                n_colors=n_colors,
                interpolate_before_map=interpolate_before_map,
                cmap=cmap,
                label=label,
                reset_camera=reset_camera,
                scalar_bar_args=scalar_bar_args,
                show_scalar_bar=show_scalar_bar,
                multi_colors=True,
                name=name,
                texture=texture,
                render_points_as_spheres=render_points_as_spheres,
                render_lines_as_tubes=render_lines_as_tubes,
                smooth_shading=smooth_shading,
                split_sharp_edges=split_sharp_edges,
                ambient=ambient,
                diffuse=diffuse,
                specular=specular,
                specular_power=specular_power,
                nan_color=nan_color,
                nan_opacity=nan_opacity,
                culling=culling,
                rgb=rgb,
                categories=categories,
                silhouette=silhouette,
                use_transparency=use_transparency,
                below_color=below_color,
                above_color=above_color,
                annotations=annotations,
                pickable=pickable,
                preference=preference,
                log_scale=log_scale,
                pbr=pbr,
                metallic=metallic,
                roughness=roughness,
                render=render,
                user_matrix=user_matrix,
                component=component,
                emissive=emissive,
                copy_mesh=copy_mesh,
                backface_params=backface_params,
                show_vertices=show_vertices,
                edge_opacity=edge_opacity,
                **kwargs,
            )
            if add_axes:
                pl.add_axes()
            if add_bounding_box:
                pl.add_bounding_box()
            if show_grid:
                pl.show_grid()
            pl.show(screenshot=screenshot)
            pl.close()

        else:
            pl = pv.Plotter(off_screen=off_screen)
            mesh = assembled_mesh.copy()
            if explode:
                mesh = mesh.explode(factor=explode_factor)

            pl.add_mesh(
                mesh,
                color=color,
                style=style,
                scalars=scalars,
                clim=clim,
                show_edges=show_edges,
                edge_color=edge_color,
                point_size=point_size,
                line_width=line_width,
                opacity=opacity,
                flip_scalars=flip_scalars,
                lighting=lighting,
                n_colors=n_colors,
                interpolate_before_map=interpolate_before_map,
                cmap=cmap,
                label=label,
                reset_camera=reset_camera,
                scalar_bar_args=scalar_bar_args,
                show_scalar_bar=show_scalar_bar,
                multi_colors=multi_colors,
                name=name,
                texture=texture,
                render_points_as_spheres=render_points_as_spheres,
                render_lines_as_tubes=render_lines_as_tubes,
                smooth_shading=smooth_shading,
                split_sharp_edges=split_sharp_edges,
                ambient=ambient,
                diffuse=diffuse,
                specular=specular,
                specular_power=specular_power,
                nan_color=nan_color,
                nan_opacity=nan_opacity,
                culling=culling,
                rgb=rgb,
                categories=categories,
                silhouette=silhouette,
                use_transparency=use_transparency,
                below_color=below_color,
                above_color=above_color,
                annotations=annotations,
                pickable=pickable,
                preference=preference,
                log_scale=log_scale,
                pbr=pbr,
                metallic=metallic,
                roughness=roughness,
                render=render,
                user_matrix=user_matrix,
                component=component,
                emissive=emissive,
                copy_mesh=copy_mesh,
                backface_params=backface_params,
                show_vertices=show_vertices,
                edge_opacity=edge_opacity,
                **kwargs,
            )
            if add_axes:
                pl.add_axes()
            if add_bounding_box:
                pl.add_bounding_box()
            if show_grid:
                pl.show_grid()
            pl.show(screenshot=screenshot)
            pl.close()

    def get_mesh(self) -> Optional[pv.UnstructuredGrid]:
        """
        Return a copy of the final assembled mesh, not the live model mesh.

        To intentionally access live mesh arrays, use ``model.assembled_mesh``.
        A returned copy can be inspected or saved independently.

        Returns:
            mesh (pv.UnstructuredGrid | None): Mesh copy, or None if absent.
        """
        assembled_mesh = self._model_assembled_mesh()
        if assembled_mesh is None:
            return None
        return assembled_mesh.copy()

    # Big announcement box
    def _announce_assembly(self, elapsed_seconds: Optional[float] = None):
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            handlers=[logging.StreamHandler(sys.stdout)],
        )
        assembled_mesh = self._model_assembled_mesh()
        if assembled_mesh is None:
            logging.warning("No assembled mesh found. Cannot report mesh partitions.")
            return
        partitions = len(np.unique(assembled_mesh.cell_data["Core"]))
        n_points = assembled_mesh.n_points
        n_cells = assembled_mesh.n_cells
        n_sections = len(self._assembly_sections)
        elapsed_text = f"{elapsed_seconds:.2f} s" if elapsed_seconds is not None else "n/a"
        BOLD = "\033[1m"
        RESET = "\033[0m"
        full_message = (
            f"{BOLD}Resource notice{RESET}\n"
            f"Assembly time: {BOLD}{elapsed_text}{RESET}\n"
            f"Assembly sections: {BOLD}{n_sections}{RESET}\n"
            f"Mesh points: {BOLD}{n_points}{RESET}\n"
            f"Mesh cells: {BOLD}{n_cells}{RESET}\n"
            f"Mesh partitions: {BOLD}{partitions}{RESET}\n"
        )

        print(full_message)

    def reset(self) -> None:
        """Clear the final mesh and all section registrations.

        Source mesh parts and their element/material definitions are retained.
        Recreate sections before assembling again. This does not delete files
        or clear all model managers; use ``model.clear_model()`` for the latter.
        """
        self.delete_assembled_mesh()
        self.clear()


class AssemblySection:
    """
    A class representing a group of mesh parts combined into a single mesh.

    The AssemblySection class takes multiple mesh parts, combines them into a single
    mesh, and optionally partitions the mesh for parallel computing. Section
    registration with the assembler is performed by ``Assembler.create_section(...)``,
    which assigns a unique tag for identification.

    This class is responsible for:
    - Validating mesh parts before assembly
    - Merging mesh parts with appropriate metadata
    - Managing degrees of freedom consistency
    - Partitioning the mesh for parallel processing
    - Storing references to elements and materials

    Attributes:
        meshparts_list (List[MeshPart]): List of MeshPart objects in this section
        num_partitions (int): Number of partitions for parallel processing
        partition_algorithm (str): Algorithm used for partitioning the mesh
        merge_points (bool): Whether points are merged during assembly
        mesh (pyvista.UnstructuredGrid): The assembled mesh
        elements (List[Element]): Elements used in this assembly section
        materials (List[Material]): Materials used in this assembly section
        actor: PyVista actor for visualization
        tag (int): Unique tag assigned by the Assembler
    """

    __doc_controls__ = {"summary": True, "members": ["tag", "meshparts", "plot"]}

    def __init__(
        self,
        meshpart_manager,
        meshparts: List[str],
        num_partitions: int = 1,
        partition_algorithm: str = "kd-tree",
        partitioner: Optional[str] = None,
        merge_points: bool = True,
        merge_in_final: bool = True,
        progress_callback=None,
        mass_merging: str = "sum",
        tolerance: float = 1e-05,
    ) -> None:
        """
        Initialize an AssemblySection by combining multiple mesh parts.

        This constructor takes a list of mesh part names, validates them, combines them
        into a single mesh, and optionally partitions the result. Registration with
        the assembler happens in ``Assembler.create_section(...)``.

        If the partition algorithm is "kd-tree" and num_partitions is not a power of 2,
        it will be automatically rounded up to the next power of 2.

        Args:
            meshparts (List[str]): List of mesh part names to be assembled. These must be
                                  names of previously created MeshPart instances.
            num_partitions (int, optional): Number of partitions for parallel processing.
                                          For kd-tree, will be rounded to next power of 2.
                                          Defaults to 1 (no partitioning).
            partition_algorithm (str, optional): Backward-compatible name for the mesh partitioner.
                                               Prefer using ``partitioner``.
                                               Defaults to "kd-tree".
            partitioner (str, optional): Mesh partitioner name (Femora terminology), e.g. "kd-tree",
                                         "morton", "geometric".
                                         If provided, it overrides ``partition_algorithm``.
            mass_merging (str, optional): Method for merging mass properties of mesh parts.
                                          Options are "sum" or "average". Defaults to "sum".
            merge_points (bool, optional): Whether to merge points that are within a
                                           tolerance distance when assembling mesh parts.
                                           Defaults to True.


        Raises:
            ValueError: If no valid mesh parts are provided, if the partition algorithm
                      is invalid, or if mesh assembly fails
        """
        # Validate and collect mesh parts
        self._meshpart_manager = meshpart_manager
        self.meshparts_list = self._validate_mesh_parts(meshparts)

        # Configuration parameters
        self.num_partitions = num_partitions
        if partitioner is not None:
            partition_algorithm = partitioner
        self.partition_algorithm = partition_algorithm
        # Validate partitioner (Femora terminology: partitioner, not OpenSees algorithm)
        PartitionerRegistry.validate(self.partition_algorithm)

        if self.partition_algorithm == "kd-tree":
            # If a non-power of two value is specified for
            # n_partitions, then the load balancing simply
            # uses the power-of-two greater than the requested value
            if self.num_partitions & (self.num_partitions - 1) != 0:
                self.num_partitions = 2 ** self.num_partitions.bit_length()

        # Initialize tag to None
        self._tag = None
        self.merge_points = merge_points
        self.merge_in_final = bool(merge_in_final)
        if mass_merging not in ["sum", "average"]:
            raise ValueError(
                f"Invalid mass merging method: {mass_merging}. Must be 'sum' or 'average'."
            )
        self.mass_merging = mass_merging

        # Assembled mesh attributes
        self.mesh: Optional[pv.UnstructuredGrid] = None
        self.elements: List[Element] = []
        self.materials: List[Material] = []
        self.tolerance = tolerance

        # Assemble the mesh first
        try:
            self._assemble_mesh(progress_callback=progress_callback)
        except Exception as e:
            # If mesh assembly fails, raise the original exception
            raise

        self.actor = None

    @property
    def tag(self) -> int:
        """
        Get the unique tag for this AssemblySection.

        The tag is a unique identifier assigned by the assembler when the section
        is registered through ``Assembler.create_section(...)``. It can be used to
        retrieve the section from the assembler later.

        Returns:
            int: Unique tag assigned by the Assembler

        Raises:
            ValueError: If the section hasn't been successfully added to the Assembler
        """
        if self._tag is None:
            raise ValueError("AssemblySection has not been successfully created")
        return self._tag

    def _validate_mesh_parts(self, meshpart_names: List[str]) -> List[MeshPart]:
        """
        Validate and retrieve mesh parts.

        This internal method checks that all specified mesh part names exist
        in the MeshPart registry and retrieves the corresponding MeshPart objects.
        It also verifies that at least one valid mesh part is provided.

        Args:
            meshpart_names (List[str]): List of mesh part names to validate

        Returns:
            List[MeshPart]: List of validated MeshPart objects

        Raises:
            ValueError: If any specified mesh part doesn't exist or if no valid mesh parts are found
        """
        validated_meshparts = []
        for name in meshpart_names:
            meshpart = self._meshpart_manager.get(name)
            if meshpart is None:
                raise ValueError(f"Mesh with name '{name}' does not exist")
            validated_meshparts.append(meshpart)

        if not validated_meshparts:
            raise ValueError("No valid mesh parts were provided")

        return validated_meshparts

    @staticmethod
    def _snap_points(points, tol=1e-6):
        """
        Snap points within tolerance to the first representative point
        using KDTree.
        """
        points = np.ascontiguousarray(points)
        tree = cKDTree(points)
        groups = tree.query_ball_tree(tree, tol)

        visited = np.zeros(len(points), dtype=bool)
        snapped = points.copy()

        for i in range(len(points)):
            if visited[i]:
                continue
            cluster = np.asarray(groups[i], dtype=np.intp)
            rep = points[i]  # pick the first point
            snapped[cluster] = rep
            visited[cluster] = True

        return snapped

    def _ensure_ndf_array(self, mesh: pv.UnstructuredGrid, default_ndf: int):
        """
        Ensures the mesh has an 'ndf' point data array.
        If missing, it attempts to derive it from 'ElementTag' cell data to respect
        unique sentinels (e.g., for GhostNodeElements).
        """
        if "ndf" in mesh.point_data:
            return

        n_points = mesh.n_points

        # If no ElementTag, we must use the default for all points
        if "ElementTag" not in mesh.cell_data:
            if "ndf" not in mesh.point_data:
                mesh.point_data["ndf"] = np.full(n_points, default_ndf, dtype=np.uint16)
            return

        # Start with default
        ndf_values = np.full(n_points, default_ndf, dtype=np.uint16)
        element_tags = mesh.cell_data["ElementTag"]
        unique_tags = np.unique(element_tags)

        mesh_maker = self._meshpart_manager._mesh_maker
        for tag in unique_tags:
            element = mesh_maker.element.get(tag)
            if element:
                ele_ndof = element.get_ndof()
                if ele_ndof != default_ndf:
                    # Update points belonging to these cells
                    cell_indices = np.where(element_tags == tag)[0]
                    for cell_idx in cell_indices:
                        start = mesh.offset[cell_idx]
                        end = mesh.offset[cell_idx + 1]
                        pids = mesh.cell_connectivity[start:end]
                        ndf_values[pids] = ele_ndof

        mesh.point_data["ndf"] = ndf_values

    def _assemble_mesh(self, progress_callback=None):
        """
        Assemble mesh parts into a single mesh.

        This internal method performs the actual assembly of mesh parts into a single
        PyVista UnstructuredGrid. It:
        1. Validates degrees of freedom consistency
        2. Starts with the first mesh part as the base
        3. Adds metadata to the mesh (ElementTag, MaterialTag, Region, etc.)
        4. Merges subsequent mesh parts one by one
        5. Optionally partitions the resulting mesh for parallel processing

        The assembled mesh is stored in the 'mesh' attribute, with cell data arrays
        for ElementTag, MaterialTag, Region, and Core (partition ID).

        Raises:
            ValueError: If mesh parts have different degrees of freedom and this causes
                      assembly to fail, or if any other error occurs during assembly
        """
        if progress_callback is None:
            assembler = self._meshpart_manager._mesh_maker.assembler

            def progress_callback(v, msg=""):
                Progress.callback(
                    v,
                    msg,
                    desc=f"Assembly Section: {len(assembler._assembly_sections) + 1}",
                )

        # Start with the first mesh
        first_meshpart = self.meshparts_list[0]
        first_mesh = first_meshpart.mesh.copy()

        # Collect elements and materials
        ndf = 0
        if first_meshpart.element:
            ndf = first_meshpart.element._ndof
            matTag = first_meshpart.element.get_material_tag()
            EleTag = first_meshpart.element.tag
            sectionTag = first_meshpart.element.get_section_tag()
        elif hasattr(first_meshpart, "ndof"):  # Handling CompositeMesh
            ndf = first_meshpart.ndof
            matTag = getattr(first_meshpart, "material_tag", 0)
            EleTag = getattr(first_meshpart, "element_tag", 0)
            sectionTag = getattr(first_meshpart, "section_tag", 0)
        else:
            ndf = FEMORA_MAX_NDF  # Default fallback
            matTag = getattr(first_meshpart, "material_tag", 0)
            EleTag = getattr(first_meshpart, "element_tag", 0)
            sectionTag = getattr(first_meshpart, "section_tag", 0)

        regionTag = first_meshpart.region.tag
        meshTag = first_meshpart.tag

        # Add initial metadata to the first mesh
        n_cells = first_mesh.n_cells
        n_points = first_mesh.n_points

        # ensure Mass array exists
        if "Mass" not in first_mesh.point_data:
            first_mesh.point_data["Mass"] = np.zeros((n_points, FEMORA_MAX_NDF), dtype=np.float32)

        # add cell and point data - ONLY IF NOT EXISTS
        if "ElementTag" not in first_mesh.cell_data:
            first_mesh.cell_data["ElementTag"] = np.full(n_cells, EleTag, dtype=np.uint16)
        if "MaterialTag" not in first_mesh.cell_data:
            first_mesh.cell_data["MaterialTag"] = np.full(n_cells, matTag, dtype=np.uint16)
        if "SectionTag" not in first_mesh.cell_data:
            first_mesh.cell_data["SectionTag"] = np.full(n_cells, sectionTag, dtype=np.uint16)

        self._ensure_ndf_array(first_mesh, ndf)

        first_mesh.cell_data["Region"] = np.full(n_cells, regionTag, dtype=np.uint16)
        first_mesh.cell_data["MeshPartTag_celldata"] = np.full(n_cells, meshTag, dtype=np.uint16)
        first_mesh.point_data["MeshPartTag_pointdata"] = np.full(n_points, meshTag, dtype=np.uint16)
        self._meshpart_manager._mesh_maker._assign_femora_part_data(
            first_mesh,
            kind="meshpart",
            name=first_meshpart.user_name,
            source_tag=meshTag,
        )
        # Merge subsequent meshes
        n_sections = len(self.meshparts_list)
        perc = 1 / n_sections * 100
        progress_callback(perc, f"merged meshpart {1}/{n_sections}")
        self.mesh = pv.MultiBlock([first_mesh])  # Start with the first mesh as a MultiBlock
        for idx, meshpart in enumerate(self.meshparts_list[1:], start=2):
            second_mesh = meshpart.mesh.copy()

            ndf = 0
            if meshpart.element:
                ndf = meshpart.element._ndof
                matTag = meshpart.element.get_material_tag()
                EleTag = meshpart.element.tag
                sectionTag = meshpart.element.get_section_tag()
            elif hasattr(meshpart, "ndof"):
                ndf = meshpart.ndof
                matTag = getattr(meshpart, "material_tag", 0)
                EleTag = getattr(meshpart, "element_tag", 0)
                sectionTag = getattr(meshpart, "section_tag", 0)
            else:
                ndf = FEMORA_MAX_NDF
                matTag = getattr(meshpart, "material_tag", 0)
                EleTag = getattr(meshpart, "element_tag", 0)
                sectionTag = getattr(meshpart, "section_tag", 0)

            regionTag = meshpart.region.tag
            meshTag = meshpart.tag
            n_cells_second = second_mesh.n_cells
            n_points_second = second_mesh.n_points
            if "Mass" not in second_mesh.point_data:
                second_mesh.point_data["Mass"] = np.zeros(
                    (n_points_second, FEMORA_MAX_NDF), dtype=np.float32
                )
            # add cell and point data to the second mesh
            if "ElementTag" not in second_mesh.cell_data:
                second_mesh.cell_data["ElementTag"] = np.full(
                    n_cells_second, EleTag, dtype=np.uint16
                )
            if "MaterialTag" not in second_mesh.cell_data:
                second_mesh.cell_data["MaterialTag"] = np.full(
                    n_cells_second, matTag, dtype=np.uint16
                )

            if "SectionTag" not in second_mesh.cell_data:
                second_mesh.cell_data["SectionTag"] = np.full(
                    n_cells_second, sectionTag, dtype=np.uint16
                )

            self._ensure_ndf_array(second_mesh, ndf)

            second_mesh.cell_data["Region"] = np.full(n_cells_second, regionTag, dtype=np.uint16)

            second_mesh.cell_data["MeshPartTag_celldata"] = np.full(
                n_cells_second, meshTag, dtype=np.uint16
            )
            second_mesh.point_data["MeshPartTag_pointdata"] = np.full(
                n_points_second, meshTag, dtype=np.uint16
            )
            self._meshpart_manager._mesh_maker._assign_femora_part_data(
                second_mesh,
                kind="meshpart",
                name=meshpart.user_name,
                source_tag=meshTag,
            )
            # Merge with tolerance and optional point merging
            self.mesh.append(second_mesh)
            perc = idx / n_sections * 100
            progress_callback(perc, f"merged meshpart {idx}/{n_sections}")

        self.mesh = self.mesh.combine(
            merge_points=False,
            tolerance=1e-5,
        )
        if self.merge_points:
            mass = None
            if self.mass_merging == "sum":
                # Avoid averaging Mass in clean(); rebuild it explicitly from PointMergeMap.
                mass = np.asarray(self.mesh.point_data.pop("Mass"), dtype=np.float32)

            # fist we snap points within tolerance to the first representative point
            points = self._snap_points(self.mesh.points, tol=self.tolerance)
            self.mesh.points = points

            self.mesh = self.mesh.clean(
                tolerance=self.tolerance,
                remove_unused_points=False,
                produce_merge_map=True,
                average_point_data=True,
                merging_array_name="ndf",
                progress_bar=False,
            )

            # make the ndf array uint16
            self.mesh.point_data["ndf"] = self.mesh.point_data["ndf"].astype(np.uint16, copy=False)
            # make the MeshPartTag_pointdata array uint16
            self.mesh.point_data["MeshPartTag_pointdata"] = self.mesh.point_data[
                "MeshPartTag_pointdata"
            ].astype(np.uint16, copy=False)

            if self.mass_merging == "sum":
                merge_map = np.asarray(self.mesh.field_data["PointMergeMap"]).reshape(-1)
                Mass = np.zeros((self.mesh.number_of_points, FEMORA_MAX_NDF), dtype=np.float32)

                if mass is not None:
                    nonzero_rows = np.any(mass != 0.0, axis=1)
                    if np.any(nonzero_rows):
                        np.add.at(Mass, merge_map[nonzero_rows], mass[nonzero_rows])

                self.mesh.point_data["Mass"] = Mass

            del self.mesh.field_data["PointMergeMap"]

        # partition the mesh
        self.mesh.cell_data["Core"] = np.zeros(self.mesh.n_cells, dtype=int)
        if self.num_partitions > 1:
            core_ids = PartitionerRegistry.partition(
                self.mesh,
                self.num_partitions,
                partitioner=self.partition_algorithm,
            )
            self.mesh.cell_data["Core"] = core_ids.astype(int)

    @property
    def meshparts(self) -> List[str]:
        """
        Get the names of mesh parts in this AssemblySection.

        This property returns a list of the user-friendly names of all mesh parts
        included in this assembly section. These are the names that were originally
        provided when creating the mesh parts.

        Returns:
            List[str]: Names of mesh parts included in this assembly section
        """
        return [meshpart.user_name for meshpart in self.meshparts_list]

    def assign_actor(self, actor: Any) -> None:
        """
        Assign a PyVista actor to the assembly section.

        This method associates a visualization actor with the assembly section,
        which can be used for rendering the mesh in a visualization pipeline.

        Args:
            actor: PyVista actor to assign to this assembly section for visualization
        """
        self.actor = actor

    def plot(
        self, off_screen: bool = False, screenshot: Optional[str] = None, **kwargs: Any
    ) -> None:
        """
        Plot the assembled mesh using PyVista.

        This method visualizes the assembled mesh for the assembly section.
        It uses the PyVista plotting capabilities to render the mesh with
        optional parameters for customization.

        Args:
            off_screen (bool): Render off-screen.
            screenshot (str): File path to save the screenshot.
            **kwargs (Any): Additional keyword arguments to customize the plot (e.g., color, opacity)

        """
        if self.mesh is None:
            raise ValueError("Mesh has not been assembled yet")
        else:
            self.mesh.plot(off_screen=off_screen, screenshot=screenshot, **kwargs)
