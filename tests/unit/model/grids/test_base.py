# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Grid tests"""

from copy import deepcopy

import numpy as np
import pytest
from numpy.testing import assert_equal
from power_grid_model import ComponentType

from power_grid_model_ds._core.model.graphs.models.rustworkx import RustworkxGraphModel
from power_grid_model_ds._core.model.grids.base import Grid
from power_grid_model_ds.arrays import LineArray, NodeArray
from tests.fixtures.grid_classes import ExtendedGrid
from tests.fixtures.grids import build_basic_grid

# pylint: disable=missing-function-docstring,missing-class-docstring


@pytest.mark.parametrize("base_attr", ["_id_tracker", "graphs"])
def test_grid_has_base_attributes(base_attr: str):
    grid = Grid.empty()
    assert isinstance(grid, Grid)
    assert hasattr(grid, base_attr), f"Grid is missing '{base_attr}' attribute"


@pytest.mark.parametrize("component_type", list(ComponentType))
def test_grid_has_component_type(component_type: ComponentType):
    """Test if all components have the same dtype"""
    grid = Grid.empty()
    assert hasattr(grid, component_type.value), f"Grid is missing attribute for component type '{component_type.value}'"


def test_initialize_empty_extended_grid():
    grid = ExtendedGrid.empty()
    assert isinstance(grid, ExtendedGrid)


def test_from_extended_grid():
    extended_grid = build_basic_grid(ExtendedGrid.empty())
    grid = Grid.from_extended(extended_grid)
    assert not isinstance(grid, ExtendedGrid)
    assert_equal(grid.line.data, extended_grid.line.data[grid.line.columns])
    assert grid.node.size
    assert grid.branches.size
    assert grid.graphs.active_graph.nr_nodes == len(grid.node)
    assert grid.graphs.complete_graph.nr_nodes == len(grid.branches)

    assert extended_grid.ids == grid.ids
    assert extended_grid.max_id == grid.max_id


def test_basic_grid_fixture(basic_grid: Grid):
    grid = basic_grid

    # The grid consists of 6 nodes
    assert len(grid.node) == 6
    # 1 of these is a source
    assert len(grid.source) == 1
    # 4 of these have a load attaches
    assert len(grid.sym_load) == 4

    inactive_mask = np.logical_or(grid.line.from_status == 0, grid.line.to_status == 0)
    inactive_lines = grid.line[inactive_mask]
    # we have placed 1 normally open point
    assert len(inactive_lines) == 1

    # All nodes should be in both graphs
    assert len(grid.graphs.active_graph.external_ids) == len(grid.node)
    assert len(grid.graphs.complete_graph.external_ids) == len(grid.node)

    nr_branches = len(grid.line) + len(grid.transformer) + len(grid.link)
    assert nr_branches == grid.graphs.complete_graph.nr_branches
    assert nr_branches - 1 == grid.graphs.active_graph.nr_branches

    inactive_mask = np.logical_or(grid.line.from_status == 0, grid.line.to_status == 0)
    inactive_lines = grid.line[inactive_mask]
    # we have placed 1 normally open point
    assert len(inactive_lines) == 1

    assert len(grid.line) + len(grid.transformer) + len(grid.link) - 1 == grid.graphs.active_graph.nr_branches
    assert len(grid.line) + len(grid.transformer) + len(grid.link) == grid.graphs.complete_graph.nr_branches


@pytest.mark.parametrize("grid_class", [Grid, ExtendedGrid])
def test_repr_includes_graph_and_arrays(grid_class: type[Grid]):
    basic_grid = build_basic_grid(grid_class.empty())
    repr_str = repr(basic_grid)

    assert "graphs=GraphContainer(" in repr_str
    assert "active_graph=" in repr_str
    assert "complete_graph=" in repr_str

    assert "node=" in repr_str
    assert "line=" in repr_str
    assert "link=" in repr_str
    assert "transformer=" in repr_str
    assert "sym_load=" in repr_str
    assert "source=" in repr_str

    # arrays without data should not be included in repr()
    assert "generic_branch=" not in repr_str
    assert "asym_line=" not in repr_str


class TestGridEquality:
    def test_grids_equal(self, basic_grid: Grid):
        grid1 = basic_grid
        grid2 = deepcopy(grid1)
        assert grid1 == grid2

    def test_different_nodes(self, basic_grid: Grid):
        grid1 = basic_grid
        grid2 = deepcopy(grid1)
        # modify a node
        grid2.node.u_rated[0] += 1000.0

        assert grid1 != grid2


def test_deepcopy_keeps_graphs_and_arrays_independent(basic_grid: Grid):
    copied_grid = deepcopy(basic_grid)

    # Graph should be a different object, but equal otherwise
    assert copied_grid.graphs is not basic_grid.graphs
    assert copied_grid.graphs == basic_grid.graphs

    # When I add a node and a branch
    added_node_id = 999
    copied_grid.graphs.active_graph.add_node(added_node_id)
    copied_grid.graphs.active_graph.add_branch(101, added_node_id)

    # Then these changes should not be in the original graph
    assert added_node_id not in basic_grid.graphs.active_graph.external_ids
    assert not basic_grid.graphs.active_graph.has_branch(101, added_node_id)

    # But should be present in the copied graph
    assert added_node_id in copied_grid.graphs.active_graph.external_ids
    assert copied_grid.graphs.active_graph.has_branch(101, added_node_id)


def test_deepcopy_copies_dynamic_attributes(basic_grid: Grid):
    graph: RustworkxGraphModel = basic_grid.graphs.active_graph  # type: ignore[assignment]

    # When the graph object has additional attributes filled
    graph._three_winding_nodes.add((1, 2, 3))
    extra_state = {"items": [1], "owner": graph}
    vars(graph)["extra_state"] = extra_state

    # And is deepcopied
    copied_graph = deepcopy(graph)
    copied_state = vars(copied_graph)["extra_state"]

    # Then we see that all attributes are different object to the original
    assert copied_graph._graph is not graph._graph
    assert copied_graph._internal_to_external is not graph._internal_to_external
    assert copied_graph._external_to_internal is not graph._external_to_internal
    assert copied_graph._three_winding_nodes == graph._three_winding_nodes
    assert copied_graph._three_winding_nodes is not graph._three_winding_nodes
    assert copied_state is not extra_state
    assert copied_state["items"] is not extra_state["items"]
    assert copied_state["owner"] is copied_graph

    # And changing them, doesnt effect the original objects
    copied_state["items"].append(2)
    copied_graph._three_winding_nodes.add((3, 4, 5))
    assert extra_state["items"] == [1]
    assert (3, 4, 5) not in graph._three_winding_nodes


def test_grid_repr_includes_graph_and_array_info(basic_grid: Grid):
    repr_str = repr(basic_grid)

    assert "graphs=GraphContainer(" in repr_str
    assert "node=" in repr_str
    assert "line=" in repr_str
    assert "RustworkxGraphModel(nodes=6, branches=5, active_only=True)" in repr_str
    assert "RustworkxGraphModel(nodes=6, branches=6, active_only=False)" in repr_str


class TestGrid:
    def test_different_lines(self, basic_grid: Grid):
        grid1 = basic_grid
        grid2 = build_basic_grid(Grid.empty())
        # modify a line
        grid2.line.r1[0] += 0.01
        assert grid1 != grid2

    def test_different_type(self):
        grid1 = build_basic_grid(ExtendedGrid.empty())
        grid2 = Grid.from_extended(grid1)

        assert grid1 != grid2

    def test_extended_grid_equality(self):
        """Extended grids get the default __eq__ from dataclasses.
        Make sure it works, since we had a bug in our original implementation where it failed for extended grids.
        """
        grid1 = build_basic_grid(ExtendedGrid.empty())
        grid2 = deepcopy(grid1)

        assert grid1 == grid2

    def test_extended_grid_inequality(self):
        """Extended grids get the default __eq__ from dataclasses.
        Make sure it works, since we had a bug in our original implementation where it failed for extended grids.
        """
        grid1 = build_basic_grid(ExtendedGrid.empty())
        grid2 = deepcopy(grid1)
        grid2.node.u_rated[0] += 1000.0

        assert grid1 != grid2

    def test_reindex_ids_updates_graphs(self):
        """Test that reindex_ids() updates the graphs correctly"""
        grid = Grid.empty()
        nodes = NodeArray.empty(3)
        nodes.id = [1, 2, 9999]
        grid.append(nodes, check_max_id=False)

        lines = LineArray.empty(2)
        lines.id = [100, 200]
        lines.from_node = [1, 2]
        lines.to_node = [2, 9999]
        grid.append(lines, check_max_id=False)

        grid.reindex_ids()

        assert grid.ids == {1, 2, 3, 4, 5}
        assert grid.node.id.tolist() == [1, 2, 5]
        assert grid.line.id.tolist() == [3, 4]

        path, num_edges = grid.graphs.complete_graph.get_shortest_path(1, 5)
        assert path == [1, 2, 5]
        assert num_edges == 2
