# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

from __future__ import annotations

from typing import Any, Sequence

import h5py
import numpy as np

SCHEMA_VERSION = (1, 19)

_INT32_MIN = int(np.iinfo(np.int32).min)
_INT32_MAX = int(np.iinfo(np.int32).max)


class ModelFileGroup:
    """One group of a FemoraX model file.

    A model file is a tree of named groups. Each group holds attributes
    (scalars, short vectors and strings) and datasets (arrays). Components
    write their own part of the model through this object in their ``export``
    method, so no component handles the file format itself.

    Attribute values follow the conventions of the model file: ``bool`` is
    stored as ``uint8``, ``int`` as ``int32``, ``float`` as ``float64``, and a
    sequence as an array of its element type.

    Note:
        - The layout of the model file, and the meaning of every group,
          attribute and dataset, is specified by FemoraX in its
          ``schema/v0/README.md``.
        - Components must pass real-valued quantities as ``float`` (for example
          ``float(self.factor)``), so an integral value is not stored as an
          integer.

    Example:
        ```python
        from femora.io.model_file import ModelFile

        with ModelFile("model.femorax.h5") as out:
            series = out.group("time_series/1")
            series.attributes(type="Linear", factor=1.0)
            print(series.path)
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": False,
        "members": ["group", "attributes", "dataset", "path"],
    }

    def __init__(self, group: h5py.Group) -> None:
        """Wrap an open HDF5 group.

        Args:
            group: Open group of a model file.
        """
        self._group = group

    @property
    def path(self) -> str:
        """Return the absolute path of this group inside the model file.

        Returns:
            str: Slash-separated path, ``"/"`` for the root group.
        """
        return self._group.name

    def group(self, name: str, /, **attributes: Any) -> "ModelFileGroup":
        """Create a child group, or open it when it exists, and set attributes.

        Args:
            name: Child path relative to this group. Intermediate groups of a
                slash-separated path are created as needed. Positional only, so
                an attribute may itself be called ``name``.
            **attributes: Attributes written on the child group, converted as
                described in [attributes][femora.io.model_file.ModelFileGroup.attributes].

        Returns:
            ModelFileGroup: The child group.
        """
        child = ModelFileGroup(self._group.require_group(name))
        child.attributes(**attributes)
        return child

    def attributes(self, **values: Any) -> None:
        """Write attributes on this group.

        A value of ``None`` writes nothing, so optional attributes can be passed
        unconditionally and are omitted when unset.

        Args:
            **values: Attribute names and values. Each value must be a ``bool``,
                an ``int``, a ``float``, a ``str``, or a sequence of numbers.

        Raises:
            TypeError: If a value has an unsupported type.
            ValueError: If an integer does not fit in ``int32``.
        """
        for name, value in values.items():
            if value is not None:
                self._group.attrs[name] = _attribute_value(name, value)

    def dataset(self, name: str, values: Sequence[Any] | np.ndarray, dtype: str) -> None:
        """Write an array as a dataset of this group.

        Args:
            name: Dataset name.
            values: Array-like values, of any shape.
            dtype: Stored element type, ``"int32"`` or ``"float64"``.

        Raises:
            ValueError: If ``dtype`` is not ``"int32"`` or ``"float64"``, or if
                an integer does not fit in ``int32``.
        """
        if dtype == "int32":
            data = np.asarray(values, dtype=np.int64)
            if data.size and (data.min() < _INT32_MIN or data.max() > _INT32_MAX):
                raise ValueError(f"Dataset '{name}' in {self.path} has integers outside the int32 range")
            data = data.astype(np.int32)
        elif dtype == "float64":
            data = np.asarray(values, dtype=np.float64)
        else:
            raise ValueError(f"Unsupported dataset type '{dtype}'; use 'int32' or 'float64'")
        self._group.create_dataset(name, data=data)


class ModelFile(ModelFileGroup):
    """FemoraX model file opened for writing.

    The root group of a new HDF5 file, written with the file format of HDF5
    1.10 so that FemoraX can read it. An existing file of the same name is
    replaced. Use it as a context manager so the file is always closed.

    Example:
        ```python
        from femora.io.model_file import ModelFile

        with ModelFile("model.femorax.h5") as out:
            out.attributes(ndm=3)
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": False,
        "members": ["__init__", "close"],
    }

    def __init__(self, filename: str) -> None:
        """Create the file and open its root group.

        Args:
            filename: Path of the model file to create.
        """
        self._file = h5py.File(filename, "w", libver=("earliest", "v110"))
        super().__init__(self._file)

    def close(self) -> None:
        """Close the file; later writes through this object fail."""
        self._file.close()

    def __enter__(self) -> "ModelFile":
        """Return this file for use in a ``with`` statement.

        Returns:
            ModelFile: This file.
        """
        return self

    def __exit__(self, *exc_info: Any) -> None:
        """Close the file when the ``with`` statement ends.

        Args:
            *exc_info: Exception type, value and traceback, or ``None`` values.
        """
        self.close()


def export_component(component: Any, out: ModelFileGroup) -> None:
    """Write a component into its group of a model file.

    Args:
        component: Femora component with an ``export(out)`` method.
        out: Group that receives the component.

    Raises:
        NotImplementedError: If the component has no ``export`` method, that is,
            the model-file export does not support it yet.
    """
    export = getattr(component, "export", None)
    if export is None:
        raise unsupported(component)
    export(out)


def unsupported(component: Any) -> NotImplementedError:
    """Return the error for a component that the model-file export does not support.

    Args:
        component: Femora component without a model-file form.

    Returns:
        NotImplementedError: Error naming the component's class and the Tcl
        export as the alternative.
    """
    return NotImplementedError(
        f"{type(component).__name__} cannot be exported to a FemoraX model file yet; "
        "use model.export_to_tcl() to run this model with OpenSees"
    )


def _attribute_value(name: str, value: Any) -> Any:
    """Convert a Python value to the stored type of a model-file attribute.

    Args:
        name: Attribute name, used in error messages.
        value: ``bool``, ``int``, ``float``, ``str`` or a sequence of numbers.

    Returns:
        Any: NumPy scalar or array, or the string unchanged.

    Raises:
        TypeError: If the value has an unsupported type.
        ValueError: If an integer does not fit in ``int32``.
    """
    if isinstance(value, str):
        return value
    if isinstance(value, (bool, np.bool_)):
        return np.uint8(value)
    if isinstance(value, (int, np.integer)):
        if not _INT32_MIN <= int(value) <= _INT32_MAX:
            raise ValueError(f"Attribute '{name}' = {value} does not fit in int32")
        return np.int32(value)
    if isinstance(value, (float, np.floating)):
        return np.float64(value)
    if isinstance(value, (list, tuple, np.ndarray)):
        array = np.asarray(value)
        if array.dtype.kind == "b":
            return array.astype(np.uint8)
        if array.dtype.kind in "iu":
            if array.size and (array.min() < _INT32_MIN or array.max() > _INT32_MAX):
                raise ValueError(f"Attribute '{name}' has integers outside the int32 range")
            return array.astype(np.int32)
        if array.dtype.kind == "f":
            return array.astype(np.float64)
    raise TypeError(f"Attribute '{name}' has unsupported type {type(value).__name__}")
