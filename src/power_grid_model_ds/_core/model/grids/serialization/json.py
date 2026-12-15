# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Serialization utilities for Grid objects using power-grid-model serialization with extensions support."""

import dataclasses
import json
import logging
import math
from pathlib import Path
from typing import TYPE_CHECKING, Any

from power_grid_model import DatasetType

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.graphs.container import GraphContainer, HasGraphs
from power_grid_model_ds.manage_ids import rebuild_ids

if TYPE_CHECKING:
    # Import only for type checking to avoid circular imports at runtime
    from power_grid_model_ds._core.model.grids.base import OldGrid


_logger = logging.getLogger(__name__)

_SERIALIZATION_VERSION = "1.0"
_GRID_SERIALIZATION_TYPE = "grid"
_SUPPORTED_SERIALIZATION_TYPES = {_GRID_SERIALIZATION_TYPE, DatasetType.input.value}


def serialize_to_json[G: OldGrid](grid: G, path: Path, strict: bool = True, **kwargs) -> Path:
    """Save a Grid object to JSON format using power-grid-model serialization with extensions support.

    Args:
        grid: The Grid object to serialize
        path: The file path to save to
        strict: Whether to raise an error if the grid object is not serializable.
        **kwargs: Keyword arguments forwarded to json.dump (for example, indent, sort_keys,
            ensure_ascii, etc.).
    Returns:
        Path: The path where the file was saved
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    json_data = serialize_to_dict(grid=grid, strict=strict, **kwargs)
    with path.open("w", encoding="utf-8") as f:
        json.dump(json_data, f, **kwargs)
    return path


def serialize_to_dict[G: OldGrid](grid: G, strict: bool = True, **kwargs) -> dict:
    """Serialize a Grid object to a Python dict.

    Args:
        grid: The Grid object to serialize
        strict: Whether to raise an error if the grid object is not serializable.
        **kwargs: Keyword arguments forwarded to json.dumps for serializability checks (e.g. cls).
    Returns:
        dict: A PGM-DS dict representation of the grid.
    """
    serialized_data = {}

    for field in dataclasses.fields(grid):
        if field.name in ["graphs", "_id_tracker"]:
            continue

        field_value = getattr(grid, field.name)

        if isinstance(field_value, FancyArray):
            serialized_data[field.name] = _serialize_array(field_value)
            continue

        if _is_serializable(field_value, strict, **kwargs):
            serialized_data[field.name] = field_value

    return {
        "version": _SERIALIZATION_VERSION,
        "type": _GRID_SERIALIZATION_TYPE,
        "data": serialized_data,
    }


def deserialize_from_json[G: OldGrid](path: Path, target_grid_class: type[G]) -> G:
    """Load a Grid object from JSON format with cross-type loading support.

    Args:
        path: The file path to load from
        target_grid_class: Grid class to load into.

    Returns:
        OldGrid: The deserialized Grid object of the specified target class
    """
    with path.open(encoding="utf-8") as f:
        json_data = json.load(f)
    return deserialize_from_dict(data=json_data, target_grid_class=target_grid_class)


def deserialize_from_dict[G: OldGrid](data: dict, target_grid_class: type[G]) -> G:
    """Load a Grid object from a Python dict.

    Args:
        data: A dict as produced by ``serialize_to_dict``.
        target_grid_class: Grid class to load into.

    Returns:
        OldGrid: The deserialized Grid object of the specified target class
    """
    _validate_serialization_metadata(data)

    grid = target_grid_class()
    _restore_grid_values(grid, data["data"])
    rebuild_ids(grid)
    if isinstance(grid, HasGraphs) and grid.graphs is not None:
        grid.graphs = GraphContainer.from_grid(grid)
    return grid


def serialize_to_json_string[G: OldGrid](grid: G, strict: bool = True, **kwargs) -> str:
    """Serialize a Grid to a JSON string (in memory, no file I/O).

    Args:
        grid: The Grid object to serialize.
        strict: Whether to raise an error if the grid is not serializable.
        **kwargs: Forwarded to json.dumps (e.g. indent, sort_keys, cls).
    Returns:
        str: A JSON string representation of the grid.
    """
    data = serialize_to_dict(grid=grid, strict=strict, **kwargs)
    return json.dumps(data, **kwargs)


def deserialize_from_json_string[G: OldGrid](json_string: str, target_grid_class: type[G]) -> G:
    """Load a Grid from a JSON string.

    Args:
        json_string: A JSON string as produced by ``serialize_to_json_string``.
        target_grid_class: Grid class to load into.
    Returns:
        OldGrid: The deserialized Grid object.
    """
    return deserialize_from_dict(data=json.loads(json_string), target_grid_class=target_grid_class)


def _restore_grid_values[G: OldGrid](grid: G, json_data: dict) -> None:
    """Restore arrays to the grid."""
    for attr_name, attr_values in json_data.items():
        if not hasattr(grid, attr_name):
            _logger.warning("Unexpected attribute '%s'", attr_name)
            continue

        grid_attr = getattr(grid, attr_name)
        attr_class = grid_attr.__class__
        if isinstance(grid_attr, FancyArray):
            array = _deserialize_array(array_data=attr_values, array_class=attr_class)
            setattr(grid, attr_name, array)
            continue

        # load other values
        setattr(grid, attr_name, attr_class(attr_values))


def _validate_serialization_metadata(data: dict) -> None:
    """Validate serialization metadata when present, while accepting legacy files."""
    version = data.get("version")
    if "version" in data and version != _SERIALIZATION_VERSION:
        raise ValueError(f"Unsupported serialization version: {version!r}")

    serialization_type = data.get("type")
    if "type" in data and serialization_type not in _SUPPORTED_SERIALIZATION_TYPES:
        raise ValueError(f"Unsupported serialization type: {serialization_type!r}")


def _serialize_array(array: FancyArray) -> list[dict[str, Any]]:
    return [{name: _replace_nan_with_none(record[name].item()) for name in array.columns} for record in array]


def _deserialize_array(array_data: list[dict[str, Any]], array_class: type[FancyArray]) -> FancyArray:
    if not array_data:
        return array_class()

    array_columns = set(array_class.get_dtype().names)

    data_as_dict_of_lists: dict[str, Any] = {}
    for column in array_columns:
        column_data = [row[column] for row in array_data if column in row]
        if len(column_data) not in [0, len(array_data)]:
            raise ValueError(
                f"Some records in column '{column}' have missing values. "
                f"For defaulted columns, either provide all values or none."
            )
        if column_data:
            data_as_dict_of_lists[column] = column_data

    all_columns_in_array_data = set().union(*(row.keys() for row in array_data))
    extra_columns = all_columns_in_array_data - array_columns
    if extra_columns:
        _logger.warning("Ignoring extra columns %s from array data for %s.", extra_columns, array_class.__name__)
    return array_class(**data_as_dict_of_lists)


def _is_serializable(value: Any, strict: bool, **kwargs) -> bool:
    # Check if a value is JSON serializable.
    try:
        json.dumps(value, **kwargs)
    except TypeError as error:
        msg = f"Failed to serialize '{value}'. You can set strict=False to ignore this attribute."
        if strict:
            raise TypeError(msg) from error
        _logger.warning(msg)
        return False
    return True


def _replace_nan_with_none(value: Any) -> Any:
    """Replace a NaN value with a JSON-compatible null value."""
    if isinstance(value, float) and math.isnan(value):
        return None
    return value
