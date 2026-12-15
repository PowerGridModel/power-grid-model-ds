# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0
import copy
import logging
from dataclasses import fields
from typing import TYPE_CHECKING, Literal, overload

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.graphs.container import GraphContainer
from power_grid_model_ds._core.model.graphs.models.base import BaseGraphModel
from power_grid_model_ds._core.model.graphs.models.rustworkx import RustworkxGraphModel
from power_grid_model_ds.grid import Grid

if TYPE_CHECKING:
    from .base import OldGrid


_logger = logging.getLogger(__name__)


def create_grid_from_other_grid[G: Grid](grid_class: type[G], other: Grid) -> G:
    """See Grid.from_similar()"""
    new_grid = grid_class()

    # Add nodes first, so that branches can reference them
    new_grid.add(new_grid.node.__class__.from_similar(other.node))

    matching_keys = set(new_grid._array_types.keys()).intersection(other._array_types.keys())
    matching_arrays = {name: getattr(new_grid, name) for name in matching_keys}

    for attr_name, array_class in matching_arrays.items():
        if attr_name == "node":
            continue  # already added
        other_array = getattr(other, attr_name)
        new_array = array_class.from_similar(other_array)
        new_grid.add(new_array, check_max_id=False)
    return new_grid


def create_empty_grid[G: Grid](grid_class: type[G], graph_model: type[BaseGraphModel] = RustworkxGraphModel) -> G:
    """See Grid()"""
    empty_fields = grid_class._get_empty_fields()  # noqa # pylint: disable=protected-access
    empty_fields["graphs"] = GraphContainer.empty(graph_model=graph_model)
    return grid_class(**empty_fields)


@overload
def merge_grids[G: Grid](grid: G, other_grid: G, mode: Literal["recalculate_ids"]) -> int: ...


@overload
def merge_grids[G: Grid](grid: G, other_grid: G, mode: Literal["keep_ids"]) -> None: ...


def merge_grids(grid, other_grid, mode: Literal["keep_ids", "recalculate_ids"]):
    """See Grid.merge()"""

    if type(grid) is not type(other_grid):
        raise TypeError("Both grids should be of the same class (to ensure they have the same arrays)")

    other_grid_all_arrays = list(other_grid.all_arrays())

    match mode:
        case "recalculate_ids":
            other_grid_all_arrays = copy.deepcopy(other_grid_all_arrays)
            offset = grid.max_id
            _increment_grid_ids_by_offset(other_grid_all_arrays, offset)
        case "keep_ids":
            offset = None
        case _:
            raise NotImplementedError(f"Merge mode {mode} is not implemented")

    # Append all arrays from the other grid to this grid
    for array in other_grid_all_arrays:
        grid.add(array, check_max_id=False)

    if mode == "keep_ids":
        try:
            grid.check_ids()
        except ValueError as e:
            raise ValueError("Asset ids are not unique after merging! Use mode='recalculate_ids' to avoid this.") from e

    return offset


def _increment_grid_ids_by_offset(all_arrays: list[FancyArray], offset: int) -> None:
    for array in all_arrays:
        for column in array.get_id_columns():
            _update_id_column(array, column, offset)


def _update_id_column(array: FancyArray, column: str, offset: int) -> None:
    mask = array.is_empty(column)
    array[column][~mask] += offset
