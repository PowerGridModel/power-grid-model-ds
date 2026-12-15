# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

import numpy as np
import pytest
from power_grid_model import PowerGridModel

from power_grid_model_ds import convert_grid_to_pgm, convert_pgm_to_grid, update_grid
from tests.fixtures.grid_builders import build_basic_grid
from tests.fixtures.grid_classes import BasicGrid, ExtendedGrid


def test_convert_grid_to_pgm_uses_pgm_fields_and_omits_empty_arrays():
    grid = build_basic_grid(ExtendedGrid())

    input_data = convert_grid_to_pgm(grid)

    assert "node" in input_data
    assert "line" in input_data
    assert "three_winding_transformer" not in input_data
    assert "u" not in input_data["node"].dtype.names
    assert "analysis_flag" not in input_data["node"].dtype.names
    assert "loading_factor" not in input_data["line"].dtype.names
    assert np.array_equal(input_data["node"]["id"], grid.node.id)


def test_convert_pgm_to_grid_preserves_grid_type_and_arrays(input_data_pgm):
    grid = BasicGrid()

    result = convert_pgm_to_grid(input_data_pgm, grid)

    assert result is grid
    assert np.array_equal(grid.node.id, input_data_pgm["node"]["id"])
    assert np.array_equal(grid.line.from_node, input_data_pgm["line"]["from_node"])
    assert np.array_equal(grid.source.id, input_data_pgm["source"]["id"])


def test_convert_pgm_to_extended_grid_keeps_array_defaults(input_data_pgm):
    grid = ExtendedGrid()

    convert_pgm_to_grid(input_data_pgm, grid)

    assert np.all(grid.node.u == 0.0)
    assert np.all(grid.node.analysis_flag == 0)
    assert np.all(grid.line.i_from == 0.0)
    assert np.all(grid.line.loading_factor == 0.0)


def test_convert_pgm_to_grid_checks_ids(input_data_pgm):
    duplicate_input = dict(input_data_pgm)
    duplicate_lines = duplicate_input["line"].copy()
    duplicate_lines["id"][0] = duplicate_input["node"]["id"][0]
    duplicate_input["line"] = duplicate_lines

    with pytest.raises(ValueError, match="Duplicates found"):
        convert_pgm_to_grid(duplicate_input, BasicGrid())


def test_update_grid_copies_pgm_output_fields_to_extended_arrays(input_data_pgm):
    grid = convert_pgm_to_grid(input_data_pgm, ExtendedGrid())
    output_data = PowerGridModel(convert_grid_to_pgm(grid)).calculate_power_flow()

    update_grid(grid, output_data)

    node_output_by_id = dict(zip(output_data["node"]["id"], output_data["node"]["u"], strict=True))
    line_output_by_id = dict(zip(output_data["line"]["id"], output_data["line"]["i_from"], strict=True))
    assert np.allclose(grid.node.u, [node_output_by_id[record_id] for record_id in grid.node.id])
    assert np.allclose(grid.line.i_from, [line_output_by_id[record_id] for record_id in grid.line.id])


def test_update_grid_rejects_output_ids_in_a_different_order(input_data_pgm):
    grid = convert_pgm_to_grid(input_data_pgm, ExtendedGrid())
    output_data = PowerGridModel(convert_grid_to_pgm(grid)).calculate_power_flow()
    reordered_output_data = dict(output_data)
    reordered_output_data["node"] = output_data["node"][::-1]

    with pytest.raises(ValueError, match="IDs must match in order"):
        update_grid(grid, reordered_output_data)
