# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

from dataclasses import dataclass, fields
from typing import Any

import numpy as np
from numpy.typing import NDArray
from power_grid_model import ComponentType
from power_grid_model.data_types import BatchDataset

from power_grid_model_ds import OldGrid
from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.dtypes.typing import NDArray3
from power_grid_model_ds.grid import Grid


def extend_grid_dynamically(base_grid_class: type[Grid], extra_dataset: BatchDataset) -> type[OldGrid]:
    """Add extra attributes to the grid's component arrays based on the provided dataset,
    and return a new Grid class with the extended schema."""
    grid_annotations = {}
    for field in fields(base_grid_class):
        grid_attr = field.name
        base_class = field.type
        if (
            isinstance(base_class, type)
            and issubclass(base_class, FancyArray)
            and grid_attr in ComponentType
            and grid_attr in extra_dataset
        ):
            class_dict = _get_class_dict(base_class, grid_attr, extra_dataset)
            grid_annotations[grid_attr] = type(f"Dynamic{base_class.__name__}", (base_class,), class_dict)
        else:
            grid_annotations[grid_attr] = base_class

    DynamicGridClass = type("DynamicDynamicGrid", (base_grid_class,), {"__annotations__": grid_annotations})

    return dataclass(DynamicGridClass)


def _get_class_dict(base_class: type[FancyArray], grid_attr: str, extra_dataset: BatchDataset) -> dict[str, Any]:
    """Get the class dictionary for the dynamically created array class, including new annotations and defaults."""
    extra_array_dtype = extra_dataset[ComponentType(grid_attr)].dtype
    if not extra_array_dtype.fields:
        raise ValueError(f"Expected a structure numpy array got {extra_array_dtype}")

    extra_array_types: dict[str, Any] = {}
    for attr in extra_array_dtype.fields:
        if attr in base_class.__annotations__:
            continue

        dtype = extra_array_dtype.fields[attr][0]
        if dtype.subdtype is not None and dtype.subdtype[1] == (3,):
            extra_array_types[attr] = NDArray3[dtype.subdtype[0]]  # type: ignore
        else:
            extra_array_types[attr] = NDArray[dtype]  # type: ignore

    return {
        "__annotations__": {**getattr(base_class, "__annotations__", {}), **extra_array_types},
        "_defaults": getattr(base_class, "_defaults", {}),
    }


def dynamic_grid_obj_from_grid(dynamic_grid_class: type[OldGrid], grid: OldGrid):
    """Create new object of dynamic_grid_class type using data from grid object."""
    dynamic_grid_obj = dynamic_grid_class.empty()

    for field in fields(grid.__class__):
        grid_attr = field.name
        array = getattr(grid, grid_attr)
        if not isinstance(array, FancyArray):
            continue

        dynamic_grid_array = getattr(dynamic_grid_obj, grid_attr).__class__.empty(array.shape)
        for array_attr in array.columns:
            setattr(dynamic_grid_array, array_attr, getattr(array, array_attr))
        setattr(dynamic_grid_obj, grid_attr, dynamic_grid_array)

    return dynamic_grid_obj


def get_attr_data_from_dataset(
    dataset: BatchDataset, comp_type: ComponentType, attr: str, pgm_id: int
) -> tuple[np.ndarray, np.ndarray]:
    """Find the data for the given component type, attribute, and pgm_id from a batch dataset across all scenarios.
    Only returns if there is valid data (not all empty values) for the given pgm_id for all scenarios of dataset."""
    array_mask = dataset[comp_type]["id"] == pgm_id

    scenario_indices, _ = np.nonzero(array_mask)
    match_data = dataset[comp_type][attr][array_mask]
    return scenario_indices, match_data
