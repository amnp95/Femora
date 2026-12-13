# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

import numpy as np
import pyvista as pv
import contextlib
import copy
import io
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, List, Dict, Union, Optional, Tuple

from femora.core.meshpart_base import MeshPart
from femora.components.mesh.general_meshparts import CompositeMesh
from femora.components.element.elastic_beam_column import ElasticBeamColumnElement
from femora.components.element.ghost_node import GhostNodeElement
from femora.components.region.regions import ElementRegion
from femora.core.material_base import Material
from femora.tools.sections import aisc
from femora.core.element_base import Element
from femora.core.pattern_base import Pattern
from femora.constants import FEMORA_MAX_NDF
from femora.tools.buildings.building import Building


class FEMA_SAC_SteelFrame(Building):
    """
    Represents a FEMA/SAC Steel Frame benchmark building.
    
    Defaults to the SAC 9-Story (LA9) configuration if no geometry is provided,
    but can be initialized with custom bays, stories, and sections.
    """
    def __init__(
        self,
        name_prefix: str = "FEMA_SAC_Frame",
        x_bays: Optional[List[float]] = None,
        y_bays: Optional[List[float]] = None,
        story_heights: Optional[List[float]] = None,
        section_map: Optional[Dict[str, List[Union[str, Tuple]]]] = None,
        defaults: Optional[Dict[str, str]] = None,
        n_ele_col: int = 1,
        n_ele_beam: int = 1,
        length_unit_system: str = 'm',
        origin: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        floor_masses: Optional[List[float]] = None
    ):
        unit_system_low = length_unit_system.lower()
        section_unit_system = unit_system_low
        if unit_system_low == 'in':
            inch = 1.0
        elif unit_system_low == 'ft':
            inch = 0.0833333
        elif unit_system_low == 'm':
            inch = 0.0254
        elif unit_system_low == 'cm':
            inch = 0.00254
        elif unit_system_low == 'mm':
            inch = 0.000254
        else:
            raise ValueError(f"Invalid unit system: {length_unit_system}")

        # --- 1. Geometry Setup ---
        # Default to SAC 9-Story (LA9) geometry if not provided
        if x_bays is None:
            self.x_bays = [360.0 * inch] * 3
        else:
            self.x_bays = x_bays
            
        if y_bays is None:
            self.y_bays = [360.0 * inch] * 3
        else:
            self.y_bays = y_bays
            
        if story_heights is None:
            self.story_heights = [144.0 * inch, 216.0 * inch] + [156.0 * inch] * 8
        else:
            self.story_heights = story_heights
            
        self.name_prefix = name_prefix
        self.n_ele_col = n_ele_col
        self.n_ele_beam = n_ele_beam
        self.section_unit_system = section_unit_system
        self.origin = origin
        
        # Derived Geometry Stats
        self.num_x_grid = len(self.x_bays) + 1
        self.num_y_grid = len(self.y_bays) + 1
        self.num_stories = len(self.story_heights)

        # --- 1.5 Mass Setup ---
        # Default to zero masses if not provided
        if floor_masses is None:
            self.floor_masses = [0.0] * self.num_stories
        else:
            # Validate mass list length matches stories (including roof)
            if len(floor_masses) != self.num_stories:
                raise ValueError(f"Number of floor masses ({len(floor_masses)}) must match "
                                 f"the number of stories ({self.num_stories}).")
            self.floor_masses = floor_masses

        # --- 2. Section Storage (The Grids) ---
        # Initialize defaults
        self.defaults = {
            'grav_column': 'W14X159', 
            'mom_column': 'W24X229', 
            'mom_girder': 'W27X114'
        }
        if defaults:
            self.defaults.update(defaults)
            self._user_provided_defaults = True
        else:
            self._user_provided_defaults = False

        # Grids to store specific section assignments
        # Keys: 
        #   Col: (story_1_based, x_idx, y_idx)
        #   BeamX: (story_1_based, y_idx, x_bay_idx) -> Beam along X at y_idx, starting at x_bay_idx
        #   BeamY: (story_1_based, x_idx, y_bay_idx) -> Beam along Y at x_idx, starting at y_bay_idx
        self.col_sections: Dict[Tuple[int, int, int], str] = {}
        self.beam_x_sections: Dict[Tuple[int, int, int], str] = {}
        self.beam_y_sections: Dict[Tuple[int, int, int], str] = {}
        self.region: Optional[ElementRegion] = None
        
        # Use provided map or None
        self.section_map = section_map
        
        self._initialize_sections()

    def _is_perimeter(self, i, j):
        return i == 0 or i == self.num_x_grid - 1 or j == 0 or j == self.num_y_grid - 1

    def _is_valid_column(self, story, i, j):
        return (1 <= story <= self.num_stories) and (0 <= i < self.num_x_grid) and (0 <= j < self.num_y_grid)

    def _is_valid_beam(self, story, direction, i, j):
        """
        Validates if a beam exists at this location based on FEMA/SAC pinwheel logic.
        """
        if not (1 <= story <= self.num_stories):
            return False
            
        Nx = self.num_x_grid
        Ny = self.num_y_grid

        if direction == 'X':
            # X-Beams exist on Front (j=0) and Back (j=Ny-1) faces only.
            # Front: Skips Bay 0. Valid i: 1 to Nx-2
            if j == 0:
                return 1 <= i < (Nx - 1)
            # Back: Skips Last Bay. Valid i: 0 to Nx-3
            elif j == Ny - 1:
                return 0 <= i < (Nx - 2)
            else:
                return False # Interior X-Beam

        elif direction == 'Y':
            # Y-Beams exist on Left (i=0) and Right (i=Nx-1) faces only.
            # Left: Skips Last Bay. Valid j: 0 to Ny-3
            if i == 0:
                return 0 <= j < (Ny - 2)
            # Right: Skips First Bay. Valid j: 1 to Ny-2
            elif i == Nx - 1:
                return 1 <= j < (Ny - 1)
            else:
                return False # Interior Y-Beam
                
        return False

    def set_column(self, story, x_grid, y_grid, section):
        """Set a specific column section."""
        if not self._is_valid_column(story, x_grid, y_grid):
            print(f"Warning: Column at Story {story}, Grid ({x_grid}, {y_grid}) is out of bounds. Ignoring.")
            return
        self.col_sections[(story, x_grid, y_grid)] = section

    def set_beam(self, story, direction, i, j, section):
        """Set a specific beam section."""
        if not self._is_valid_beam(story, direction, i, j):
            print(f"Warning: Beam '{direction}' at Story {story}, Start Grid ({i}, {j}) is invalid/skipped in this frame topology. Ignoring.")
            return
            
        if direction == 'X':
            self.beam_x_sections[(story, j, i)] = section
        elif direction == 'Y':
            self.beam_y_sections[(story, i, j)] = section

    def get_coordinates(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Returns the X, Y, and Z coordinates of the building grid intersections."""
        x_coords = np.cumsum([0] + list(self.x_bays)) + self.origin[0]
        y_coords = np.cumsum([0] + list(self.y_bays)) + self.origin[1]
        z_coords = np.cumsum([0] + list(self.story_heights)) + self.origin[2]
        return x_coords, y_coords, z_coords

    def _initialize_sections(self):
        """Populate the section grids based on defaults and section_map."""
        
        # 1. Fill Everything with Defaults first
        for s in range(1, self.num_stories + 1):
            # Columns
            for i in range(self.num_x_grid):
                for j in range(self.num_y_grid):
                    is_mom = self._is_perimeter(i, j)
                    def_key = 'mom_column' if is_mom else 'grav_column'
                    self.set_column(s, i, j, self.defaults[def_key])
            
            # Beams (Only Valid Ones)
            # X-Beams: j=0 and j=Ny-1
            for i in range(self.num_x_grid - 1):
                if self._is_valid_beam(s, 'X', i, 0):
                    self.set_beam(s, 'X', i, 0, self.defaults['mom_girder']) # Front
                if self._is_valid_beam(s, 'X', i, self.num_y_grid - 1):
                    self.set_beam(s, 'X', i, self.num_y_grid - 1, self.defaults['mom_girder']) # Back
            
            # Y-Beams: i=0 and i=Nx-1
            for j in range(self.num_y_grid - 1):
                if self._is_valid_beam(s, 'Y', 0, j):
                    self.set_beam(s, 'Y', 0, j, self.defaults['mom_girder']) # Left
                if self._is_valid_beam(s, 'Y', self.num_x_grid - 1, j):
                    self.set_beam(s, 'Y', self.num_x_grid - 1, j, self.defaults['mom_girder']) # Right

        # 2. If no section_map provided AND no user defaults, Load SAC 9-Story Defaults
        if self.section_map is None and not self._user_provided_defaults:
            self._load_sac_9_story_defaults()
            return
            
            
        # 3. Apply Granular Tuple Maps (Overwrites)
        if self.section_map:
            # Columns: (story, x, y, section)
            col_tuples = self.section_map.get('columns', [])
            if col_tuples:
                for item in col_tuples:
                    if isinstance(item, tuple) and len(item) == 4:
                        self.set_column(item[0], item[1], item[2], item[3])
        
        # Beams: (story, dir, i, j, section)
        beam_tuples = self.section_map.get('beams', []) if self.section_map else []

        if beam_tuples:
            for item in beam_tuples:
                if isinstance(item, tuple) and len(item) == 5:
                    self.set_beam(item[0], item[1], item[2], item[3], item[4])

    def view_story(self, story: int, mode: str = 'text'):
        """
        Visualize the layout and sections for a specific story.
        
        Args:
            story: 1-based story index.
            mode: 'text' for ASCII output, 'plot' for matplotlib window.
        """
        if not (1 <= story <= self.num_stories):
            print(f"Error: Story {story} is out of bounds (1-{self.num_stories}).")
            return

        print(f"\nStructure Layout - Story {story}")
        print("==============================")
        
        # Grid Data
        Nx = self.num_x_grid
        Ny = self.num_y_grid
        
        # Collect Data for this Story
        cols = {} # (i,j) -> section
        beams_x = {} # (j, i) -> section (Beam at j, starting at i)
        beams_y = {} # (i, j) -> section (Beam at i, starting at j)

        for i in range(Nx):
            for j in range(Ny):
                cols[(i,j)] = self.col_sections.get((story, i, j), "   ")
        
        # Note keys in beam dicts are (story, j, i) or (story, i, j)
        for (s, j, i), sect in self.beam_x_sections.items():
            if s == story: beams_x[(j, i)] = sect
            
        for (s, i, j), sect in self.beam_y_sections.items():
            if s == story: beams_y[(i, j)] = sect

        if mode == 'text':
            # Matrix Mode: Print separate tables for clarity
            
            cell_w = 15
            
            def print_row(label, cells):
                row_str = f"{label:<8} |"
                for c in cells:
                    row_str += f"{c:^{cell_w}} |"
                print(row_str)
            
            def print_sep(n_cols):
                print("-" * (8 + 2 + n_cols * (cell_w + 3)))

            # 1. Columns Matrix
            print("\n[COLUMNS] (Y-Rows x X-Cols)")
            # Header (X-Grid Indices)
            header_cells = [f"X{i}" for i in range(Nx)]
            print_row("Grid", header_cells)
            print_sep(Nx)
            
            # Rows (Y-Grid Indices, Top to Bottom)
            for j in range(Ny - 1, -1, -1):
                row_cells = []
                for i in range(Nx):
                    sect = cols.get((i,j), " ")
                    row_cells.append(sect)
                print_row(f"Y{j}", row_cells)
            
            # 2. X-Beams Matrix
            print("\n[X-BEAMS] (Y-Rows x Bays)")
            # Header (Bays)
            header_cells = [f"Bay{i}" for i in range(Nx - 1)]
            print_row("Grid", header_cells)
            print_sep(Nx - 1)
            
            for j in range(Ny - 1, -1, -1):
                row_cells = []
                for i in range(Nx - 1):
                    # Beam starts at i
                    sect = beams_x.get((j,i), "-")
                    # If None, use "-"
                    if sect is None: sect = "-"
                    row_cells.append(sect)
                print_row(f"Y{j}", row_cells)

            # 3. Y-Beams Matrix
            print("\n[Y-BEAMS] (Bays x X-Cols)")
            # Header (X-Cols)
            header_cells = [f"X{i}" for i in range(Nx)]
            print_row("Grid", header_cells)
            print_sep(Nx)
            
            # Rows (Bays, Top to Bottom)
            for j in range(Ny - 2, -1, -1):
                row_cells = []
                for i in range(Nx):
                    # Beam starts at j
                    sect = beams_y.get((i,j), "-")
                    if sect is None: sect = "-"
                    row_cells.append(sect)
                print_row(f"Bay{j}", row_cells)
            print("")

        elif mode == 'plot':
            try:
                import matplotlib.pyplot as plt
            except ImportError:
                print("Error: matplotlib is required for 'plot' mode.")
                return

            fig, ax = plt.subplots(figsize=(10, 8))
            
            # Setup Grid
            X = [0]
            for b in self.x_bays: X.append(X[-1] + b)
            Y = [0]
            for b in self.y_bays: Y.append(Y[-1] + b)
            
            # Plot Beams first (lines)
            # X-Beams
            for (j, i), section in beams_x.items():
                x_start, x_end = X[i], X[i+1]
                y = Y[j]
                ax.plot([x_start, x_end], [y, y], 'b-', lw=2, label='Beam' if 'Beam' not in ax.get_legend_handles_labels()[1] else "")
                ax.text((x_start+x_end)/2, y, section, ha='center', va='bottom', fontsize=8, color='blue')
                
            # Y-Beams
            for (i, j), section in beams_y.items():
                x = X[i]
                y_start, y_end = Y[j], Y[j+1]
                ax.plot([x, x], [y_start, y_end], 'g-', lw=2, label='Beam' if 'Beam' not in ax.get_legend_handles_labels()[1] else "")
                ax.text(x, (y_start+y_end)/2, section, ha='left', va='center', fontsize=8, color='green', rotation=90)
                
            # Plot Columns (markers)
            for i in range(Nx):
                for j in range(Ny):
                    sect = cols.get((i,j), "N/A")
                    ax.plot(X[i], Y[j], 'rs', markersize=10, zorder=5)
                    ax.text(X[i], Y[j], f"\n{sect}", ha='center', va='top', fontsize=8, fontweight='bold')

            ax.set_title(f"Story {story} Layout")
            ax.set_xlabel("X (in)")
            ax.set_ylabel("Y (in)")
            ax.grid(True, linestyle='--', alpha=0.5)
            ax.set_aspect('equal')
            plt.tight_layout()
            plt.show()

    def _load_sac_9_story_defaults(self):
        """Internal helper to load the specific LA9 benchmark sections."""
        grav_columns = ["W14X159", "W14X159", "W14X159", "W14X132", "W14X132", "W14X109", "W14X109", "W14X90", "W14X90", "W14X61"]
        mom_columns  = ["W24X229", "W24X229", "W24X229", "W24X229", "W24X229", "W24X207", "W24X207", "W24X162", "W24X162", "W24X131"]
        mom_girders  = ["W27X114", "W27X114", "W27X114", "W27X94", "W27X94", "W27X94", "W24X76", "W21X62", "W21X62", "W21X62"]
        
        # Columns
        for k in range(self.num_stories):
            s = k + 1
            idx = min(k, len(grav_columns)-1)
            sect_grav = grav_columns[idx]
            sect_mom = mom_columns[idx]
            
            for i in range(self.num_x_grid):
                for j in range(self.num_y_grid):
                    is_mom = self._is_perimeter(i, j)
                    self.set_column(s, i, j, sect_mom if is_mom else sect_grav)

        # Girders
        for k in range(self.num_stories):
            s = k + 1
            idx = min(k, len(mom_girders)-1)
            sect = mom_girders[idx]
            
            # Apply to all valid beams on this story
            for key in list(self.beam_x_sections.keys()):
                if key[0] == s: self.beam_x_sections[key] = sect
            for key in list(self.beam_y_sections.keys()):
                if key[0] == s: self.beam_y_sections[key] = sect

    def build(self, model, material: Material, material_density: float=0.0) -> CompositeMesh:
        """
        Generate the steel frame geometry and return as a CompositeMesh.
        """
        
        print(f"\n--- Section Data Prepared ({self.num_stories} Stories) ---")
        print(f"Building with {len(self.col_sections)} Columns and {len(self.beam_x_sections) + len(self.beam_y_sections)} Beams configured.")
        print("-" * 60)
        
        # Coordinates
        x_coords, y_coords, z_coords = self.get_coordinates()
        
        # --- Geometry Collection ---
        elements_cache = {}
        all_points = []
        all_cells = [] 
        cell_element_tags = []
        current_point_id = 0
    
        # --- Transformations ---
        transf_col_x = model.transformation.transformation3d("Linear", 1, 0, 0, description="Column_Transf_X")
        transf_col_y = model.transformation.transformation3d("Linear", 0, 1, 0, description="Column_Transf_Y")
        transf_beam = model.transformation.transformation3d("Linear", 0, 0, 1, description="Beam_Transf")
        
        cat_transf_map = {
            "Column_Grav": transf_col_x, 
            "Column_Mom_X": transf_col_x, 
            "Column_Mom_Y": transf_col_y, 
            "Beam": transf_beam
        }
        
        def get_or_create_element(category, section_name):
            key = (category, section_name)
            if key in elements_cache: return elements_cache[key]
            
            try:
                fm_section = model.section.get(section_name)
                if fm_section is None:
                    fm_section = aisc.create_section(section_name, model, material, type="Elastic", unit_system=self.section_unit_system)
            except Exception as e:
                print(f"Warning: Issue with section {section_name}: {e}. using W14X90")
                fm_section = model.section.get('W14X90')
                if fm_section is None:
                    fm_section = aisc.create_section('W14X90', model, material, type="Elastic", unit_system=self.section_unit_system)
    
            transf = cat_transf_map.get(category, transf_col_x)
            element = model.element.beam.elastic(ndof=6, section=fm_section, transformation=transf)
            elements_cache[key] = element
            return element    
        def add_element_segment(category, section_name, p1, p2):
            nonlocal current_point_id
            element = get_or_create_element(category, section_name)
            all_points.append(p1)
            all_points.append(p2)
            all_cells.extend([2, current_point_id, current_point_id + 1])
            current_point_id += 2
            cell_element_tags.append(element.tag)

        def add_member(category, section_name, p_start, p_end, n_ele):
            p_start = np.array(p_start)
            p_end = np.array(p_end)
            vector = p_end - p_start
            
            for k in range(n_ele):
                # Linear interpolation
                t1 = k / n_ele
                t2 = (k + 1) / n_ele
                
                pt1 = p_start + t1 * vector
                pt2 = p_start + t2 * vector
                
                # Convert back to list for existing logic if needed, or keep numpy
                add_element_segment(category, section_name, pt1.tolist(), pt2.tolist())

        # --- Build Logic using Grids ---
        
        # 1. Beams (Floor 1 to Roof)
        # Valid beams are already in the dictionaries. Just iterate them.
        # But we need coordinates. Keys are (story, i, j) etc.
        
        for (s, j, i), section in self.beam_x_sections.items():
            z = z_coords[s] # Floor s elevation (Story s top)
            # Beam from i to i+1
            p1 = [x_coords[i], y_coords[j], z]
            p2 = [x_coords[i+1], y_coords[j], z]
            add_member("Beam", section, p1, p2, self.n_ele_beam)
            
        for (s, i, j), section in self.beam_y_sections.items():
            z = z_coords[s]
            # Beam from j to j+1
            p1 = [x_coords[i], y_coords[j], z]
            p2 = [x_coords[i], y_coords[j+1], z]
            add_member("Beam", section, p1, p2, self.n_ele_beam)
            
        # 2. Columns (Story 1 to N)
        for (s, i, j), section in self.col_sections.items():
            z_bot = z_coords[s-1]
            z_top = z_coords[s]
            p1 = [x_coords[i], y_coords[j], z_bot]
            p2 = [x_coords[i], y_coords[j], z_top]
            
            # Determine Transformation Category
            # Interior -> Grav. X-Face -> Mom_X. Y-Face -> Mom_Y.
            # Corner? Corners belong to both faces technically.
            # TCL says:
            #   Front/Back cols (j=0, j=Ny-1) use X-Transf.
            #   Left/Right cols (i=0, i=Nx-1) use Y-Transf.
            #   Overlap at corners?
            #   TCL Loop Structure:
            #     X-Cols Loop: hits (i,0) and (i, Ny-1).
            #     Y-Cols Loop: hits (0,j) and (Nx-1, j).
            #     Corner (0,0) is hit by... well, the loops were specific ranges.
            #     X Loop: i=1 to Nx-1 (misses 0). 
            #     Y Loop: j=0 to Ny-2 (hits 0). 
            #     So Corner (0,0) is in Y-Loop -> colTransfTagY.
            
            # Let's derive simpler logic:
            cat = "Column_Grav"
            if self._is_perimeter(i, j):
                # Corners:
                # (0,0) -> Y-Face? (Based on TCL exclusion from X-loop)
                # (Nx-1, 0) -> Y-Face? (TCL Y-loop hits it? X-Loop i goes to Nx-1... wait. range(1, Nx) hits Nx-1.)
                # Let's stick to the TCL loops' implicit assignment logic if possible, or a geometric rule.
                # Geometric rule:
                # X-Face columns (resisting X-moment) need Strong Axis perp to X? No, Strong Axis (Z) usually horizontal.
                # Standard: Web in plane of frame.
                # X-Frame (Z-axis out of page, Y-axis up). Iz is strong axis.
                # Col Transf X (1 0 0) -> VecXZ is X. Local Z aligns with global X?
                # This seems backwards. Usually VecXZ defines local Z.
                # If TransfX is Linear 1 0 0, Local y is perp to x and Z?
                # Actually, let's just use the logic from before, but per-node.
                
                # Logic:
                # if j=0 or j=Ny-1: X-Face (Transf_X).
                # ELSE (so i=0 or i=Nx-1): Y-Face (Transf_Y).
                # But what about corners (0,0)?
                # If (0,0) is X-Face, it resists X-Moment. If Y-Face, Y-Moment.
                # Corner columns participate in BOTH frames often.
                # TCL:
                # (0,0) was NOT in X-Loop (i=1..). It WAS in Y-Loop (j=0..). -> Y-Transf.
                # (Nx-1, 0) was in X-Loop (i=..Nx-1). NOT in Y-Loop (j=1..). -> X-Transf.
                # (0, Ny-1) was in X-Loop (i=0..). NOT in Y-Loop (j=0..Ny-2). -> X-Transf.
                # (Nx-1, Ny-1) was NOT in X-Loop (i..Nx-2). WAS in Y-Loop (j=1..). -> Y-Transf.
                
                if (i==0 and j==0): cat = "Column_Mom_Y"
                elif (i==self.num_x_grid-1 and j==0): cat = "Column_Mom_X"
                elif (i==0 and j==self.num_y_grid-1): cat = "Column_Mom_X"
                elif (i==self.num_x_grid-1 and j==self.num_y_grid-1): cat = "Column_Mom_Y"
                elif j==0 or j==self.num_y_grid-1: cat = "Column_Mom_X"
                else: cat = "Column_Mom_Y"
            

            add_member(cat, section, p1, p2, self.n_ele_col)
            
        # --- Construct Composite Mesh ---
        if not all_points:
            return model.meshpart.general.composite(
                user_name=f"{self.name_prefix}",
                mesh=pv.UnstructuredGrid(),
                region=model.region.element(),
            )
    
        points_array = np.array(all_points)
        cells_array = np.array(all_cells)
        num_cells = len(cell_element_tags)
        cell_types = np.array([pv.CellType.LINE] * num_cells)
        
        grid = pv.UnstructuredGrid(cells_array, cell_types, points_array)
        grid.cell_data["ElementTag"] = np.array(cell_element_tags, dtype=np.uint16)
        
        # Merge coincident points
        grid = grid.clean(tolerance=1e-5)
        # --- Explicit Element Mass Calculation ---
        # Initialize Mass Array (N, 6)
        if "Mass" not in grid.point_data:
            grid.point_data["Mass"] = np.zeros((grid.n_points, FEMORA_MAX_NDF), dtype=np.float32)
            
        if "ndf" not in grid.point_data:
            grid.point_data["ndf"] = np.full(grid.n_points, 6, dtype=np.uint16)    
        
        # Robustly get rho (handle if it's an attribute or in params dict)
        # print(material)
        rho = material_density
        # TODO: The Mass calculation is the bottleneck of this code. nedd to be vectorized.
        for i in range(grid.n_cells):

            start = grid.offset[i]
            end   = grid.offset[i+1]

            if start - end >2:
                continue

            pid1, pid2 = grid.cell_connectivity[start:end]

            # Beam end point coordinates
            p1 = grid.points[pid1]
            p2 = grid.points[pid2]

            ele_tag = grid.cell_data["ElementTag"][i]
            element = model.element.get(ele_tag)

            if not element:
                continue

            section = element.get_section()
            
            if not section:
                print("there is no sections for this element")
                raise ValueError

            # Get the section information
            A  = section.get_area()
            Iy = section.get_Iy()
            Iz = section.get_Iz()
            L = np.linalg.norm(p1 - p2) 

            # print(L,A,Iy,Iz)


            # Calculate Mass Terms
            M_trans = rho * A * L
            M_rot_torsion = rho * (Iy + Iz) * L # Polar Moment of Inertia for Torsion
            M_rot_iy = rho * Iy * L             # Weak Axis Bending Mass
            M_rot_iz = rho * Iz * L             # Strong Axis Bending Mass


            transf_name = getattr(element._transformation, 'description', "")
            # Distribute Lumped Mass (M/2) to both nodes
            for pid in [pid1, pid2]:
                # Translational Mass (Scalar, same for X,Y,Z)
                grid.point_data["Mass"][pid, 0] += M_trans / 2.0
                grid.point_data["Mass"][pid, 1] += M_trans / 2.0
                grid.point_data["Mass"][pid, 2] += M_trans / 2.0
                
                # Rotational Mass Mapping
                if "Column" in transf_name:
                    # Column (Parallel to Z)
                    # Local x (Torsion) -> Global Rz
                    # Local y (Weak)    -> Global Ry
                    # Local z (Strong)  -> Global Rx
                    grid.point_data["Mass"][pid, 3] += M_rot_iz / 2.0 # Rx
                    grid.point_data["Mass"][pid, 4] += M_rot_iy / 2.0 # Ry
                    grid.point_data["Mass"][pid, 5] += M_rot_torsion / 2.0 # Rz
                    
                elif "Beam_X" in transf_name:
                    # Beam X (Parallel to X)
                    # Local x (Torsion) -> Global Rx
                    # Local y (Weak)    -> Global Ry
                    # Local z (Strong)  -> Global Rz
                    grid.point_data["Mass"][pid, 3] += M_rot_torsion / 2.0 # Rx
                    grid.point_data["Mass"][pid, 4] += M_rot_iy / 2.0 # Ry
                    grid.point_data["Mass"][pid, 5] += M_rot_iz / 2.0 # Rz
                    
                elif "Beam_Y" in transf_name:
                    # Beam Y (Parallel to Y)
                    # Local x (Torsion) -> Global Ry
                    # Local y (Weak)    -> Global Rx
                    # Local z (Strong)  -> Global Rz
                    grid.point_data["Mass"][pid, 3] += M_rot_iy / 2.0 # Rx
                    grid.point_data["Mass"][pid, 4] += M_rot_torsion / 2.0 # Ry
                    grid.point_data["Mass"][pid, 5] += M_rot_iz / 2.0 # Rz
            




            
            
            







        # for i in range(grid.n_cells):
        #     cell = grid.get_cell(i)
        #     # cell.point_ids is a list of point indices (assuming line elements)
        #     if len(cell.point_ids) != 2:
        #         continue
                
        #     pid1, pid2 = cell.point_ids
        #     p1 = grid.points[pid1]
        #     p2 = grid.points[pid2]
        #     print(p1,p2,pid1,pid2)
            
        #     # Calculate Length
        #     L = np.linalg.norm(p1 - p2)
            
        #     # Get Element
        #     ele_tag = grid.cell_data["ElementTag"][i]
        #     element = Element._elements.get(ele_tag)
            
        #     if not element:
        #         continue 
                
        #     # Get Section Properties
        #     section = element._section
            
        #     # Helper to get property (handle attributes or params)
        #     def get_prop(obj, name, default=0.0):
        #         try:
        #             val = getattr(obj, name, None)
        #             if val is None and hasattr(obj, 'params'):
        #                 p = obj.params
        #                 if isinstance(p, dict):
        #                     val = p.get(name)
        #             return float(val) if val is not None else default
        #         except Exception as e:
        #             print(f"Error in get_prop for {name}: {e}")
        #             return default

        #     A = get_prop(section, 'A')
        #     Iy = get_prop(section, 'Iy')
        #     Iz = get_prop(section, 'Iz') # Strong axis for W-shapes usually
            
        #     # Calculate Mass Terms
        #     M_trans = rho * A * L
        #     M_rot_torsion = rho * (Iy + Iz) * L # Polar Moment of Inertia for Torsion
        #     M_rot_iy = rho * Iy * L             # Weak Axis Bending Mass
        #     M_rot_iz = rho * Iz * L             # Strong Axis Bending Mass
            
        #     # Determine Orientation & Map to Global DOFs
        #     # Global Indices: 0:Mx, 1:My, 2:Mz, 3:Rx, 4:Ry, 5:Rz
        #     transf_name = getattr(element._transformation, 'description', "")
            
        #     # Distribute Lumped Mass (M/2) to both nodes
        #     # for pid in [pid1, pid2]:
        #     #     # Translational Mass (Scalar, same for X,Y,Z)
        #     #     grid.point_data["Mass"][pid, 0] += M_trans / 2.0
        #     #     grid.point_data["Mass"][pid, 1] += M_trans / 2.0
        #     #     grid.point_data["Mass"][pid, 2] += M_trans / 2.0
                
        #         # Rotational Mass Mapping
        #         # if "Column" in transf_name:
        #         #     # Column (Parallel to Z)
        #         #     # Local x (Torsion) -> Global Rz
        #         #     # Local y (Weak)    -> Global Ry
        #         #     # Local z (Strong)  -> Global Rx
        #         #     grid.point_data["Mass"][pid, 3] += M_rot_iz / 2.0 # Rx
        #         #     grid.point_data["Mass"][pid, 4] += M_rot_iy / 2.0 # Ry
        #         #     grid.point_data["Mass"][pid, 5] += M_rot_torsion / 2.0 # Rz
                    
        #         # elif "Beam_X" in transf_name:
        #         #     # Beam X (Parallel to X)
        #         #     # Local x (Torsion) -> Global Rx
        #         #     # Local y (Weak)    -> Global Ry
        #         #     # Local z (Strong)  -> Global Rz
        #         #     grid.point_data["Mass"][pid, 3] += M_rot_torsion / 2.0 # Rx
        #         #     grid.point_data["Mass"][pid, 4] += M_rot_iy / 2.0 # Ry
        #         #     grid.point_data["Mass"][pid, 5] += M_rot_iz / 2.0 # Rz
                    
        #         # elif "Beam_Y" in transf_name:
        #         #     # Beam Y (Parallel to Y)
        #         #     # Local x (Torsion) -> Global Ry
        #         #     # Local y (Weak)    -> Global Rx
        #         #     # Local z (Strong)  -> Global Rz
        #         #     grid.point_data["Mass"][pid, 3] += M_rot_iy / 2.0 # Rx
        #         #     grid.point_data["Mass"][pid, 4] += M_rot_torsion / 2.0 # Ry
        #         #     grid.point_data["Mass"][pid, 5] += M_rot_iz / 2.0 # Rz
        
        # pl = pv.Plotter()
        # pl.add_mesh(grid,scalars="Mass")
        # pl.show()

        # --- Add Center-of-Mass Nodes at Floor Centers (Story 1 to Roof) ---
        # A center-of-mass node is placed at the geometric center of each
        # floor plan.  These nodes are useful for rigid diaphragm control
        # points, mass application, and recorders.  Each uses a unique
        # GhostNodeElement so it will never be merged with structural nodes
        # or other center-of-mass nodes during assembly.
        x_center = (x_coords[0] + x_coords[-1]) / 2.0
        y_center = (y_coords[0] + y_coords[-1]) / 2.0

        Lx = x_coords[-1] - x_coords[0]
        Ly = y_coords[-1] - y_coords[0]

        com_coords = []
        com_element_tags = []

        for story_idx in range(1, self.num_stories + 1):
            z_floor = z_coords[story_idx]

            # One GhostNodeElement per floor (unique sentinel ndf each)
            com_elem = model.element.special.ghost_node(ndof=6)

            com_coords.append([x_center, y_center, z_floor])
            com_element_tags.append(com_elem.tag)

        if com_coords:
            # pv.PolyData automatically creates one VERTEX cell per point
            com_grid = pv.PolyData(np.array(com_coords))
            com_grid = com_grid.cast_to_unstructured_grid()

            com_grid.cell_data["ElementTag"] = np.array(com_element_tags, dtype=np.uint16)

            # --- Fix: Ensure Ghost Nodes have their unique 'ndf' sentinels ---
            # This prevents them from being merged with structural nodes or each other
            # during the Assembler's cleaning step.
            com_ndfs = [model.element.get(tag).get_ndof() for tag in com_element_tags]
            com_grid.point_data["ndf"] = np.array(com_ndfs, dtype=np.uint16)

            # Initialize center-of-mass Mass array
            com_mass = np.zeros((len(com_coords), FEMORA_MAX_NDF), dtype=np.float32)

            # Apply floor_masses if provided
            if self.floor_masses is not None:
                for i in range(min(len(self.floor_masses), self.num_stories)):
                    if self.floor_masses[i] is not None:
                        fm = self.floor_masses[i]
                        com_mass[i, 0] = fm  # Mx
                        com_mass[i, 1] = fm  # My
                        com_mass[i, 2] = fm  # Mz
                        com_mass[i, 3] = fm * Ly**2 / 12.0  # Rx
                        com_mass[i, 4] = fm * Lx**2 / 12.0  # Ry
                        com_mass[i, 5] = fm * (Lx**2 + Ly**2) / 12.0  # Rz

            com_grid.point_data["Mass"] = com_mass

            # Merge center-of-mass grid into the main grid (no point merging)
            grid = grid.merge(com_grid, merge_points=False)

            print(f"Added {len(com_coords)} center-of-mass nodes at floor centers "
                  f"(x={x_center:.1f}, y={y_center:.1f}, "
                  f"z={z_coords[1]:.1f}..{z_coords[-1]:.1f})")

        self.region = model.region.element()
        return model.meshpart.general.composite(
            user_name=f"{self.name_prefix}",
            mesh=grid,
            region=self.region,
        )

    def create_rigid_diaphragms(self, model, verbose: bool = True, *, include_masters_in_region: bool = True):
        """
        Creates rigid diaphragm constraints for each floor.
        
        This method identifies the Center-of-Mass (CoM) node at each floor and
        connects it to all column endpoint nodes on that floor. It ensures
        that intermediate beam nodes (from subdivided beams) are excluded.
        
        Must be called AFTER model.assembler.assemble().

        Args:
            model: Assembled model containing this building.
            verbose: Print a floor-by-floor constraint summary.
            include_masters_in_region: Include floor masses in the building
                region's mass-proportional Rayleigh damping.
        """
        mesh = model.assembled_mesh
        if mesh is None:
            raise ValueError("Mesh must be assembled before creating rigid diaphragms.")
        
        points = mesh.points
        ndfs = mesh.point_data["ndf"]
        start_node_tag = model._start_nodetag
        
        x_coords, y_coords, z_coords = self.get_coordinates()
        
        # Round coordinates for robust matching
        x_set = {round(val, 4) for val in x_coords}
        y_set = {round(val, 4) for val in y_coords}
        x_min = float(min(x_coords)) - 1e-4
        x_max = float(max(x_coords)) + 1e-4
        y_min = float(min(y_coords)) - 1e-4
        y_max = float(max(y_coords)) + 1e-4
        structure_name = getattr(self, "name_prefix", None) or self.__class__.__name__

        if verbose:
            border = "-" * 66
            print(f"\n[{structure_name}] Rigid diaphragm creation")
            print(border)
            print(f"{'Story':<8}{'Status':<12}{'Master':<12}{'Slaves':<10}{'Z':<12}")
            print(border)
        
        for s in range(1, self.num_stories + 1):
            z_floor = z_coords[s]
            
            # 1. Potential floor nodes (vectorized search for Z)
            mask_z = np.abs(points[:, 2] - z_floor) < 1e-4
            mask_xy = (
                (points[:, 0] >= x_min)
                & (points[:, 0] <= x_max)
                & (points[:, 1] >= y_min)
                & (points[:, 1] <= y_max)
            )
            floor_indices = np.where(mask_z & mask_xy)[0]
            
            if len(floor_indices) == 0:
                if verbose:
                    print(f"{s:>5d}   {'skipped':<12}{'-':<12}{'-':<10}{z_floor:<12.3f}")
                continue
            
            floor_points = points[floor_indices]
            floor_ndfs = ndfs[floor_indices]
            
            # 2. Identify Master (CoM) node by sentinel ndf (>= 1000)
            com_mask = floor_ndfs >= 1000
            com_local_indices = np.where(com_mask)[0]
            
            if len(com_local_indices) == 0:
                if verbose:
                    print(f"{s:>5d}   {'no COM':<12}{'-':<12}{'-':<10}{z_floor:<12.3f}")
                continue
            
            # Take the first CoM node found (should be exactly one per floor)
            com_idx_in_floor = com_local_indices[0]
            com_global_idx = floor_indices[com_idx_in_floor]
            master_tag = int(com_global_idx + start_node_tag)
            
            # 3. Identify Slaves (Column endpoints)
            # A node is a column endpoint if (x,y) is exactly on the grid intersections
            # AND it's not the CoM node itself.
            slave_tags = []
            for i, p in enumerate(floor_points):
                if i == com_idx_in_floor:
                    continue
                
                px, py = round(p[0], 4), round(p[1], 4)
                if px in x_set and py in y_set:
                    # check if this intersection actually has a column
                    # To be perfectly rigorous, we should check col_sections, 
                    # but in a mostly regular frame, grid nodes ARE column nodes.
                    global_idx = floor_indices[i]
                    slave_tags.append(int(global_idx + start_node_tag))
            
            if slave_tags:
                # model.constraint.mp.create_rigid_diaphragm(
                #     direction=3, # Normal to XY plane
                #     master_node=master_tag,
                #     slave_nodes=slave_tags
                # )
                for slave_tag in slave_tags:
                    model.constraint.mp.rigid_diaphragm(
                        direction=3, # Normal to XY plane
                        master_node=master_tag,
                        slave_nodes=[slave_tag]
                    )
                if verbose:
                    print(f"{s:>5d}   {'created':<12}{master_tag:<12}{len(slave_tags):<10}{z_floor:<12.3f}")
            else:
                if verbose:
                    print(f"{s:>5d}   {'no slaves':<12}{master_tag:<12}{0:<10}{z_floor:<12.3f}")

            # Keep diaphragm master nodes vertical/rotationally stable while
            # leaving in-plane translation and Rz free for lateral modes.
            model.constraint.sp.fix(master_tag, [0, 0, 1, 1, 1, 0])
            if include_masters_in_region:
                self.region.add_nodes([master_tag])

        if verbose:
            print(border)

    def create_gravity_pattern(self, model, g: float) -> Pattern:
        """Build a plain gravity load pattern for the assembled frame.

        For each elevated floor (``z`` levels from the building grid), the
        translational mass stored in ``floor_masses`` for that story is multiplied
        by ``g`` to obtain a total vertical force, which is applied in equal parts
        at every structural grid node on that level (``num_x_grid * num_y_grid``
        nodes). Ghost center-of-mass nodes are not loaded.

        Prerequisites: :meth:`build` and mesh assembly on ``model`` must be
        completed so nodal coordinates and tags are available.

        Args:
            model: Femora model instance (``Model``) exposing ``assembler``,
                ``timeSeries``, ``pattern``, and ``_start_nodetag``.
            g: Acceleration magnitude; must combine with ``floor_masses`` units so
                ``mass * g`` is a force in the model's force unit.

        Returns:
            A ``Pattern`` instance (plain pattern with a constant time series and
            six-DOF nodal loads in global Z) ready to attach to a process or export.
        """
        mesh = model.assembled_mesh
        if mesh is None:
            raise ValueError("Mesh must be assembled before creating gravity loads.")

        ndfs = mesh.point_data.get("ndf")
        if ndfs is None:
            raise ValueError("Assembled mesh must define point_data['ndf'].")

        x_coords, y_coords, z_coords = self.get_coordinates()
        x_set = {round(float(v), 4) for v in x_coords}
        y_set = {round(float(v), 4) for v in y_coords}

        points = mesh.points
        tol = 1e-4

        ts = model.time_series.constant(factor=1.0)
        pattern = model.pattern.plain(time_series=ts, factor=1.0)
        n_per_floor = self.num_x_grid * self.num_y_grid
        if n_per_floor == 0:
            return pattern

        # Use the assembled-mesh MaskManager so NodeLoad.to_tcl can derive the
        # correct per-node MPI core list from mesh.node_core_map. Falling back
        # to explicit pids would require re-implementing that propagation and
        # is easy to drift from the assembler's partitioning.
        mask_manager = model.mask

        for k in range(1, self.num_stories + 1):
            z_floor = float(z_coords[k])
            m = (
                float(self.floor_masses[k - 1])
                if (k - 1) < len(self.floor_masses)
                else 0.0
            )
            if m == 0.0:
                continue
            fz = (m * g) / float(n_per_floor)

            mask_z = np.abs(points[:, 2] - z_floor) < tol
            floor_indices = np.where(mask_z)[0]

            selected_ids: List[int] = []
            for idx in floor_indices:
                px = round(float(points[idx, 0]), 4)
                py = round(float(points[idx, 1]), 4)
                if px not in x_set or py not in y_set:
                    continue
                if int(ndfs[idx]) >= 1000:
                    continue
                selected_ids.append(int(idx))

            if not selected_ids:
                continue

            node_mask = mask_manager.nodes.by_ids(selected_ids)
            if node_mask.is_empty():
                continue

            pattern.add_load.node(
                node_mask=node_mask,
                values=[0.0, 0.0, fz, 0.0, 0.0, 0.0],
            )
        return pattern

    def get_modes(
        self,
        num_modes: int,
        *,
        material: Optional[Union[Dict[str, object], Callable]] = None,
        material_density: Optional[float] = None,
        opensees_exe: Optional[str] = None,
        print_results: bool = False,
        plot: bool = False,
        plot_scale: Optional[float] = None,
    ) -> Dict[str, np.ndarray]:
        """Return modal frequencies, periods, and eigenvectors.

        The method builds a copy of this frame in a separate ``Model`` instance,
        applies the same gravity and diaphragm setup used by the example modal
        script, runs OpenSees in a temporary directory, and parses frequencies,
        periods, and nodal eigenvectors from OpenSees stdout.

        Args:
            num_modes: Number of eigen modes to request from OpenSees.
            material: Material definition for the isolated modal model. Use
                ``None`` to create the default A992 elastic isotropic steel
                material. Pass a ``dict`` to create an elastic isotropic
                material from values such as ``E``, ``nu``, and ``rho``. Pass a
                callable when the material must be created manually inside the
                temporary modal model.
            material_density: Density used by ``build()`` to compute member
                self-mass. This is separate from the material object because
                member mass is a building-generation calculation, while
                ``rho`` on the material is an OpenSees material parameter. If
                omitted, Femora uses ``material["rho"]`` for dict materials,
                attempts to infer density from callable-created materials, and
                otherwise falls back to the default A992 density.
            opensees_exe: Optional OpenSees executable path. If omitted, the
                ``FEMORA_OPENSEES`` environment variable is used.
            print_results: If ``True``, print a formatted table of modal
                frequencies and periods.
            plot: If ``True``, show PyVista mode-shape plots for the requested
                modes using the isolated building mesh.
            plot_scale: Optional deformation scale for plotting. If omitted,
                a scale is estimated from the mesh size and eigenvector
                magnitudes.

        Returns:
            Dictionary with ``frequencies``, ``periods``, ``node_tags``, and
            ``eigenvectors``. The eigenvector array has shape
            ``(num_modes, num_nodes, ndof)``.

        Raises:
            ValueError: If ``num_modes`` is invalid.
            RuntimeError: If OpenSees is not configured, fails to run, or does
                not return the expected modal data.

        !!! note "Material ownership"

            ``get_modes()`` builds a separate temporary ``Model()`` so modal
            analysis cannot accidentally mutate the user's active model. For
            that reason, do not pass a ``Material`` object from another model.
            Use a material dictionary or a callable factory so the material is
            created inside the temporary modal model with the correct managers
            and tags.

        Examples:
            Default A992 steel:

            ```python
            result = frame.get_modes(
                num_modes=6,
                opensees_exe=opensees_path,
                print_results=True,
            )
            ```

            Custom elastic isotropic material from a dictionary:

            ```python
            result = frame.get_modes(
                num_modes=6,
                material={
                    "name": "CustomSteel",
                    "E": 2.0e8,
                    "nu": 0.3,
                    "rho": 7.85,
                },
                opensees_exe=opensees_path,
            )
            ```

            Advanced material factory:

            ```python
            result = frame.get_modes(
                num_modes=6,
                material=lambda model: model.material.nd.elastic_isotropic(
                    "CustomSteel",
                    E=2.0e8,
                    nu=0.3,
                    rho=7.85,
                ),
                material_density=7.85,
            )
            ```
        """
        if num_modes < 1:
            raise ValueError("num_modes must be a positive integer")

        executable = opensees_exe or os.environ.get("FEMORA_OPENSEES")
        if not executable:
            raise RuntimeError(
            "OpenSees executable was not provided. Pass opensees_exe or set FEMORA_OPENSEES."
            )

        import femora as fm

        cloned_frame = FEMA_SAC_SteelFrame(
            name_prefix=self.name_prefix,
            x_bays=copy.deepcopy(self.x_bays),
            y_bays=copy.deepcopy(self.y_bays),
            story_heights=copy.deepcopy(self.story_heights),
            section_map=copy.deepcopy(self.section_map),
            defaults=copy.deepcopy(self.defaults),
            n_ele_col=self.n_ele_col,
            n_ele_beam=self.n_ele_beam,
            length_unit_system=self.section_unit_system,
            origin=copy.deepcopy(self.origin),
            floor_masses=copy.deepcopy(self.floor_masses),
        )
        cloned_frame.col_sections = copy.deepcopy(self.col_sections)
        cloned_frame.beam_x_sections = copy.deepcopy(self.beam_x_sections)
        cloned_frame.beam_y_sections = copy.deepcopy(self.beam_y_sections)

        with tempfile.TemporaryDirectory(prefix="femora_eigen_") as tmpdir:
            setup_output = io.StringIO()
            try:
                with contextlib.redirect_stdout(setup_output), contextlib.redirect_stderr(setup_output):
                    run_dir = Path(tmpdir)
                    model = fm.Model()
                    model.clear_model()
                    model.set_results_folder((run_dir / "Results").as_posix())

                    kip = 4.44822
                    inch = 0.0254
                    lb = 0.453592
                    ft = 12.0 * inch
                    default_density = 490.0 * lb / (ft * ft * ft) / 1000.0
                    steel_material, resolved_density = self._resolve_modal_material(
                        model,
                        material=material,
                        material_density=material_density,
                        default_name="Steel_A992",
                        default_E=29000.0 * kip / (inch * inch),
                        default_nu=0.3,
                        default_density=default_density,
                    )

                    building_part = cloned_frame.build(
                        model=model,
                        material=steel_material,
                        material_density=resolved_density,
                    )
                    first_mode_frequency = 0.34
                    damping = model.damping.uniform(
                        dampingRatio=0.05,
                        freql=first_mode_frequency,
                        freq2=10.0 * first_mode_frequency,
                    )
                    building_part.set_damping(damping)

                    model.assembler.create_section(
                        [cloned_frame.name_prefix],
                        num_partitions=0,
                        merge_points=True,
                        partition_algorithm="kd-tree",
                    )
                    model.assembler.assemble(merge_points=False)
                    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1, 1, 1, 1], tol=0.01)
                    cloned_frame.create_rigid_diaphragms(model, verbose=False)

                    gravity_load = cloned_frame.create_gravity_pattern(model, g=-9.81)
                    constraint_handler = model.analysis.constraint.transformation()
                    numberer = model.analysis.numberer.rcm()
                    system = model.analysis.system.bandgeneral()
                    algorithm = model.analysis.algorithm.newton()
                    test = model.analysis.test.energyincr(tol=1e-4, max_iter=10, print_flag=5)
                    integrator = model.analysis.integrator.newmark(gamma=0.6, beta=0.3025)
                    gravity = model.analysis.transient(
                        name="gravity",
                        constraint_handler=constraint_handler,
                        numberer=numberer,
                        system=system,
                        algorithm=algorithm,
                        test=test,
                        integrator=integrator,
                        dt=0.1,
                        num_steps=300,
                    )

                    start_node = model.get_start_node_tag()
                    end_node = model.get_max_node_tag()
                    eigen_tcl = f"""
wipeAnalysis
constraints Transformation
numberer RCM
system FullGeneral
test NormDispIncr 1.0e-8 10 0
algorithm Linear
integrator LoadControl 0.0
analysis Static
set numModes {num_modes}
set eigenvalues [eigen -fullGenLapack $numModes]
for {{set i 1}} {{$i <= [llength $eigenvalues]}} {{incr i}} {{
    set lambda [lindex $eigenvalues [expr {{$i - 1}}]]
    if {{$lambda <= 0.0}} {{
        puts "FEMORA_EIGENVALUE $i $lambda nan nan"
    }} else {{
        set frequency [expr {{sqrt($lambda) / (2.0 * 3.141592653589793)}}]
        set period [expr {{1.0 / $frequency}}]
        puts "FEMORA_EIGENVALUE $i $lambda $frequency $period"
    }}
}}
for {{set mode 1}} {{$mode <= $numModes}} {{incr mode}} {{
    for {{set nodeTag {start_node}}} {{$nodeTag <= {end_node}}} {{incr nodeTag}} {{
        set values [nodeEigenvector $nodeTag $mode]
        puts "FEMORA_EIGENVECTOR $mode $nodeTag $values"
    }}
}}
wipeAnalysis
"""

                    model.process.add_step(gravity_load, description="Apply gravity load")
                    model.process.add_step(gravity, description="Gravity analysis")
                    model.process.add_step(
                        model.actions.tcl("loadConst -time 0.0"),
                        description="Hold gravity loads",
                    )
                    model.process.add_step(model.actions.tcl(eigen_tcl), description="Eigen analysis")

                    tcl_file = run_dir / "model.tcl"
                    model.export_to_tcl(tcl_file.as_posix())
            except Exception:
                self._print_error_lines(setup_output.getvalue())
                raise

            completed = subprocess.run(
                [executable, tcl_file.as_posix()],
                cwd=run_dir,
                capture_output=True,
                text=True,
            )
            opensees_output = "\n".join(
                output for output in (completed.stdout, completed.stderr) if output
            )
            if completed.returncode != 0:
                if opensees_output:
                    self._print_error_lines(opensees_output)
                raise RuntimeError(f"OpenSees failed with exit code {completed.returncode}")

            result = self._parse_eigen_stdout(
                opensees_output,
                num_modes=num_modes,
                start_node=start_node,
                end_node=end_node,
            )
            if print_results:
                self._print_modal_table(
                    result["frequencies"],
                    result["periods"],
                    title="FEMA SAC Steel Frame Modal Results",
                )
            if plot:
                mesh = model.assembler.get_mesh()
                self._plot_modal_shapes(mesh, result, scale=plot_scale)

            return result

    def get_recorders(
        self,
        model,
        *,
        file_name: Optional[str] = None,
        delta_t: Optional[float] = None,
        element_responses: List[str] = ["force"],
        node_responses: List[str] = ["displacement", "acceleration"]
    ):
        """Returns an MPCO recorder for the building's elements.

        This method must be called **after** `build()` has been called to ensure 
        the building region is created.

        Args:
            model: Active Femora model (Model instance).
            file_name: Output file name with .mpco extension. Defaults to {name_prefix}.mpco.
            delta_t: Optional recorder time interval (-T dt).
            element_responses: List of element responses to record (-E). Defaults to ["force"].
            node_responses: List of element responses to record (-N). Defaults to ["displacement", "acceleration"].

        Returns:
            List containing the MPCORecorder instance.
        """
        if self.region is None:
            raise ValueError("Building region not found. Call build() first.")

        mesh = model.assembled_mesh
        if mesh is None:
            raise ValueError("Mesh must be assembled before creating recorders")


        if file_name is None:
            file_name = f"{self.name_prefix}.mpco"
        
       





        # Compute which MPI cores hold elements for this building (region+meshpart)
        cores_arg = None
        try:
            cores_arr = mesh.cell_data.get("Core")
            region_arr = mesh.cell_data.get("Region")
            meshpart_arr = mesh.cell_data.get("MeshPartTag_celldata")
            import numpy as _np

            if cores_arr is not None and region_arr is not None:
                mask = (region_arr == int(self.region.tag))
                if meshpart_arr is not None:
                    mask = mask & (meshpart_arr != 0)
                selected = _np.unique(cores_arr[mask])
                selected = [int(c) for c in selected if (isinstance(c, (int, _np.integer)) and int(c) >= 0)]
                if selected:
                    cores_arg = selected[0] if len(selected) == 1 else selected
        except Exception:
            raise RuntimeError("Error determining MPI cores for MPCO recorder. Ensure mesh has 'Core' and 'Region' cell data.")

        rec = model.recorder.mpco(
            file_name=file_name,
            element_responses=element_responses,
            node_responses=node_responses,
            regions=[self.region],
            delta_t=delta_t,
            cores=cores_arg,
        )
        return [rec]
             


def create_steel_frame(
    name_prefix: str,
    model, 
    x_bays: List[float],
    y_bays: List[float],
    story_heights: List[float],
    section_map: Dict[str, List[str]],
    material: Material,
    n_ele_col: int = 5,
    n_ele_beam: int = 5,
    section_unit_system: str = 'in',
    origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
) -> MeshPart:
    """
    Legacy wrapper for schema compatibility.
    Instantiates a FEMA_SAC_SteelFrame with provided geometry and builds it.
    """
    building = FEMA_SAC_SteelFrame(
        name_prefix=name_prefix,
        x_bays=x_bays,
        y_bays=y_bays,
        story_heights=story_heights,
        section_map=section_map,
        n_ele_col=n_ele_col,
        n_ele_beam=n_ele_beam,
        section_unit_system=section_unit_system,
        origin=origin
    )
    return building.build(model, material)
