# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Conversion and output-copy helpers for PowerGridModel datasets and Grid objects."""

import numpy as np
from power_grid_model import ComponentType, DatasetType, initialize_array
from power_grid_model.data_types import Dataset, SingleArray, SingleDataset

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds.grid import Grid
from power_grid_model_ds.manage_ids import check_ids as check_grid_ids


def convert_grid_to_pgm(grid: Grid) -> SingleDataset:
    """Convert the Grid's PowerGridModel-compatible arrays to input data."""
    input_data: SingleDataset = {}
    for component in ComponentType:
        if not hasattr(grid, component):
            continue

        internal_array = getattr(grid, component)
        pgm_array: SingleArray = initialize_array(DatasetType.input, component, internal_array.size)
        fields = _match_dtypes(pgm_array.dtype, internal_array.dtype)
        pgm_array[fields] = internal_array.data[fields]
        if pgm_array.size:
            input_data[component] = pgm_array
    return input_data


def convert_pgm_to_grid[T: Grid](
    input_data: SingleDataset,
    grid: T,
    check_ids: bool = True,
) -> T:
    """Add PowerGridModel input arrays to a Grid and return that Grid.

    Components not declared by the Grid are ignored. Fields absent from the
    PGM input retain the array's defaults.
    """
    for pgm_name in ComponentType:
        if pgm_name not in input_data or not hasattr(grid, pgm_name):
            continue

        input_component = input_data[pgm_name]
        pgm_ds_array_class: type[FancyArray] = type(getattr(grid, pgm_name))
        if isinstance(input_component, dict):
            pgm_ds_array = pgm_ds_array_class(**input_component)
        else:
            pgm_ds_array = pgm_ds_array_class(input_component)
        grid.add(**{pgm_name: pgm_ds_array}, check_max_id=False)

    if check_ids:
        check_grid_ids(grid)
    return grid


def update_grid(grid: Grid, output_data: Dataset) -> None:
    """Copy PGM output fields supported by the Grid's arrays back into the Grid."""
    for pgm_name, pgm_output_array in output_data.items():
        if not hasattr(grid, pgm_name):
            continue

        internal_array = getattr(grid, pgm_name)
        fields = _match_dtypes(pgm_output_array.dtype, internal_array.dtype)
        if "id" not in fields:
            raise ValueError(f"Cannot update {pgm_name}: both arrays must contain an 'id' field.")

        fields.remove("id")
        if not fields:
            continue

        output_ids = pgm_output_array["id"].tolist()
        if internal_array.id.tolist() != output_ids:
            raise ValueError(f"Cannot update {pgm_name}: Grid and PGM output IDs must match in order.")

        internal_array.update_by_id(
            ids=output_ids,
            **{field: pgm_output_array[field] for field in fields},
        )


def _match_dtypes(first_dtype: np.dtype, second_dtype: np.dtype) -> list[str]:
    return list(set(first_dtype.names).intersection(set(second_dtype.names)))  # type: ignore[arg-type]
