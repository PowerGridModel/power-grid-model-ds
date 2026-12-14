# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Public helpers for managing IDs in grids and array containers."""

import logging
from typing import TYPE_CHECKING

import numpy as np

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.constants import EMPTY_ID
from power_grid_model_ds._core.model.containers._id_tracker import IdTracker
from power_grid_model_ds._core.model.graphs.container import GraphContainer, HasGraphs
from power_grid_model_ds._core.model.grids._attributes import get_array_attributes

if TYPE_CHECKING:
    from power_grid_model_ds.grid import Grid

_logger = logging.getLogger(__name__)


def attach_ids(grid: "Grid", array: FancyArray) -> FancyArray:
    """Generate IDs for an empty-ID array and update the grid's tracker."""
    if not array.size:
        return array

    if (id_set := set(array.id)) != {array.get_empty_value("id")}:
        raise ValueError(f"Cannot attach ids to array that contains non-empty ids: {id_set}")

    start = grid.ids.max() + 1
    end = start + len(array)
    array.id = np.arange(start, end)
    grid.ids._add(set(array.id.tolist()), max_new_id=end - 1)  # noqa: SLF001
    return array


def rebuild_ids(grid: "Grid") -> None:
    """Rebuild the grid's ID tracker from its declared arrays."""
    ids: set[int] = set()
    for field in get_array_attributes(type(grid)):
        array = getattr(grid, field)
        if "id" not in array.columns:
            continue

        array_ids = set(array.id.tolist()) - {EMPTY_ID}
        if overlap := ids & array_ids:
            raise ValueError(f"Duplicate ids found between arrays ({array.__class__.__name__}): {overlap}")
        ids.update(array_ids)

    grid.ids = IdTracker(ids)


def check_ids(grid: "Grid", check_between_arrays: bool = True, check_within_arrays: bool = True) -> None:
    """Check IDs for duplicates within and across grid arrays."""
    seen_ids: set[int] = set()
    duplicates_between_arrays: set[int] = set()
    arrays_with_duplicates: list[type] = []

    for array in grid.all_arrays():
        if "id" not in array.columns:
            continue

        if check_within_arrays:
            duplicates = array.check_ids(return_duplicates=True)
            if duplicates is not None and duplicates.size:
                arrays_with_duplicates.append(type(array))

        array_ids = set(array.id.tolist()) - {EMPTY_ID}
        if check_between_arrays:
            duplicates_between_arrays.update(seen_ids & array_ids)
        seen_ids.update(array_ids)

    if not duplicates_between_arrays and not arrays_with_duplicates:
        return

    if duplicates_between_arrays:
        _logger.warning("The following ids occur in multiple arrays: %s!", sorted(duplicates_between_arrays))
    for array_class in arrays_with_duplicates:
        _logger.warning("%s contains duplicates!", array_class.__name__)
    raise ValueError(f"Duplicates found within {grid.__class__.__name__}!")


def reindex_ids(grid: "Grid") -> dict[int, int]:
    """Reindex all grid IDs and ID references sequentially, starting from 1."""
    mapping = {old_id: new_id for new_id, old_id in enumerate(sorted(grid.ids.as_set), start=1)}
    for array in grid.all_arrays():
        columns = array.get_id_columns() & set(array.columns)
        for column in columns:
            mask = ~array.is_empty(column)
            if mask.any():
                array[column][mask] = [mapping[int(value)] for value in array[column][mask]]

    rebuild_ids(grid)
    if isinstance(grid, HasGraphs) and grid.graphs is not None:
        grid.graphs = GraphContainer.from_grid(grid)
    return mapping
