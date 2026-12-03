# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Tests for annotation-based base grids."""

import pytest

from power_grid_model_ds._core.model.grids.basegrid import BaseGrid
from power_grid_model_ds.arrays import LineArray, NodeArray, SourceArray


class MinimalGrid(BaseGrid):
    node: NodeArray
    line: LineArray


class ExtendedMinimalGrid(MinimalGrid):
    source: SourceArray


def test_base_grid_only_initializes_declared_arrays():
    grid = MinimalGrid.empty()

    assert isinstance(grid.node, NodeArray)
    assert isinstance(grid.line, LineArray)
    assert not hasattr(grid, "source")


def test_base_grid_accepts_provided_arrays():
    node = NodeArray.empty(1)
    grid = MinimalGrid(node=node)

    assert grid.node is node
    assert isinstance(grid.line, LineArray)
    assert len(grid.line) == 0


def test_base_grid_inherits_declared_arrays():
    grid = ExtendedMinimalGrid.empty()

    assert set(ExtendedMinimalGrid._array_types) == {"node", "line", "source"}
    assert isinstance(grid.node, NodeArray)
    assert isinstance(grid.line, LineArray)
    assert isinstance(grid.source, SourceArray)


def test_base_grid_rejects_unknown_arrays():
    with pytest.raises(TypeError, match="Unknown arrays for MinimalGrid: source"):
        MinimalGrid(source=SourceArray())


def test_base_grid_rejects_a_different_array_type():
    with pytest.raises(TypeError, match="Expected node to be NodeArray, got LineArray"):
        MinimalGrid(node=LineArray())
