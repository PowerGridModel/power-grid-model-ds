# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Grid tests"""

from collections import Counter
from copy import deepcopy

import numpy as np
import pytest

from power_grid_model_ds._core.model.graphs.errors import GraphError
from power_grid_model_ds._core.model.graphs.models.base import BaseGraphModel
from power_grid_model_ds._core.model.graphs.models.rustworkx import RustworkxGraphModel
from power_grid_model_ds.errors import MissingBranchError, MissingNodeError, NoPathBetweenNodes

# pylint: disable=missing-function-docstring,missing-class-docstring


class GraphModelWithExtraState(RustworkxGraphModel):
    extra_state: list[int]
    owner: RustworkxGraphModel

    def __init__(self) -> None:
        super().__init__()
        self.extra_state = [1]
        # This self-reference verifies deepcopy memoizes the copy before copying its attributes.
        self.owner = self


class TestBasicGraphFunctions:
    def test_graph_add_node_and_branch(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)

        # both nodes exist in the external2graph mapping
        assert 1 in graph.external_ids
        assert 2 in graph.external_ids
        # the graph has the correct size
        assert graph.nr_nodes == 2
        assert graph.nr_branches == 1

    def test_add_node_already_there(self, graph: BaseGraphModel):
        graph.add_node(1)
        with pytest.raises(GraphError):
            graph.add_node(1)

    def test_add_invalid_branch(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)
        assert graph.has_branch(1, 2)

        with pytest.raises(MissingNodeError):
            graph.add_branch(1, 3)

    def test_has_node(self, graph: BaseGraphModel):
        graph.add_node(1)
        assert graph.has_node(1)
        assert not graph.has_node(2)

    def test_has_branch(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)

        assert graph.has_branch(1, 2)
        assert graph.has_branch(2, 1)  # reversed should work too
        assert not graph.has_branch(1, 3)

    def test_graph_all_branches(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)

        assert list(graph.all_branches) == [(1, 2)]

    def test_graph_all_branches_parallel(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)
        graph.add_branch(1, 2)
        graph.add_branch(2, 1)

        assert list(graph.all_branches) == [(1, 2), (1, 2), (2, 1)]

    def test_delete_invalid_node_without_error(self, graph: BaseGraphModel):
        graph.delete_node(3, raise_on_fail=False)

    def test_delete_invalid_branch_without_error(self, graph: BaseGraphModel):
        graph.delete_branch(1, 3, raise_on_fail=False)

    def test_graph_delete_connected_node(self, graph):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)

        graph.delete_node(1)  # also deletes branch 1-2

        assert graph.nr_nodes == 1
        assert graph.nr_branches == 0
        assert 2 in graph.external_ids
        assert 1 not in graph.external_ids
        assert not graph.has_branch(1, 2)

    def test_remove_invalid_node(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)

        with pytest.raises(MissingNodeError):
            graph.delete_node(3)

    def test_remove_invalid_branch(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)

        with pytest.raises(MissingBranchError):
            graph.delete_branch(1, 3)

        with pytest.raises(MissingBranchError):
            graph.delete_branch(1, 2)

    # pylint: disable=protected-access
    def test_internal_ids_after_node_deletion(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_node(3)

        internal_id_0 = graph.external_to_internal(1)
        internal_id_1 = graph.external_to_internal(2)
        internal_id_2 = graph.external_to_internal(3)
        assert graph._has_node(internal_id_0)
        assert graph._has_node(internal_id_1)
        assert graph._has_node(internal_id_2)

        # now delete node 2, this can change the internal mapping
        graph.delete_node(2)

        internal_id_0 = graph.external_to_internal(1)
        internal_id_2 = graph.external_to_internal(3)

        assert graph._has_node(internal_id_0)
        assert graph._has_node(internal_id_2)

    def test_graph_in_branches(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)
        graph.add_branch(1, 2)
        graph.add_branch(2, 1)

        assert list(graph.in_branches(1)) == [(2, 1), (2, 1), (2, 1)]
        assert list(graph.in_branches(2)) == [(1, 2), (1, 2), (1, 2)]


class TestAdjacent:
    @pytest.mark.parametrize(
        ("node", "neighbours"),
        [
            pytest.param(1, [2, 5], id="neighbours node 1"),
            pytest.param(2, [1, 3], id="neighbours node 2"),
            pytest.param(3, [2], id="neighbours node 3"),
            pytest.param(4, [5], id="neighbours node 4"),
            pytest.param(5, [1, 4], id="neighbours node 5"),
        ],
    )
    def test_adjacent_no_excluding(self, graph_with_2_routes, node, neighbours):
        actual_neighbours = graph_with_2_routes.adjacent(node)
        assert sorted(actual_neighbours) == neighbours

    def test_adjacent_no_neighbours(self, graph_with_2_routes):
        # When we have a node with no neighbours
        graph_with_2_routes.add_node(10)

        # We should get an empty list
        assert graph_with_2_routes.adjacent(10) == []

    @pytest.mark.parametrize(
        ("excluding", "neighbours"),
        [
            pytest.param({2}, [5], id="exlude 2"),
            pytest.param({}, [2, 5], id="empty exclude"),
            pytest.param({4}, [2, 5], id="exclude irrelevant node"),
            pytest.param([2, 5], [], id="exclude all (as list)"),
        ],
    )
    def test_adjacent_with_excluding(self, graph_with_2_routes, excluding, neighbours):
        actual_neighbours = graph_with_2_routes.adjacent(node_id=1, excluding=excluding)
        assert sorted(actual_neighbours) == neighbours


class TestTmpRemoveNodes:
    def test_tmp_remove_nodes(self, graph_with_2_routes: BaseGraphModel) -> None:
        graph = graph_with_2_routes

        assert graph.nr_branches == 4

        # add parallel branches to test whether they are restored correctly
        graph.add_branch(1, 5)
        graph.add_branch(5, 1)

        assert graph.nr_nodes == 5
        assert graph.nr_branches == 6

        before_sets = [frozenset(branch) for branch in graph.all_branches]
        counter_before = Counter(before_sets)

        with graph.tmp_remove_nodes([1, 2]):
            assert graph.nr_nodes == 3
            assert list(graph.all_branches) == [(5, 4)]

        assert graph.nr_nodes == 5
        assert graph.nr_branches == 6

        after_sets = [frozenset(branch) for branch in graph.all_branches]
        counter_after = Counter(after_sets)
        assert counter_before == counter_after

    def test_tmp_remove_nodes_array_input(self, graph_with_2_routes: BaseGraphModel) -> None:
        with graph_with_2_routes.tmp_remove_nodes(np.array([1, 2])):  # type: ignore[arg-type]
            pass

        # check that the external ids are still all integers instead of e.g. np.int
        assert all([isinstance(e_id, int) for e_id in graph_with_2_routes.external_ids])

    def test_invalid_tmp_remove_nodes(self, graph_with_2_routes: BaseGraphModel) -> None:
        original_graph = deepcopy(graph_with_2_routes)
        assert graph_with_2_routes.nr_nodes == 5
        assert graph_with_2_routes.nr_branches == 4

        # When we remove node 1 and then an non-existing node that crashes the process
        with pytest.raises(MissingNodeError), graph_with_2_routes.tmp_remove_nodes([1, 99]):
            pass

        # The remaining graph object should still contain the same nodes and edges.
        assert graph_with_2_routes.nr_nodes == 5
        assert graph_with_2_routes.nr_branches == 4
        assert graph_with_2_routes == original_graph


class TestTmpRemoveBranches:
    def test_tmp_remove_branches(self, graph_with_2_routes: BaseGraphModel):
        graph = deepcopy(graph_with_2_routes)

        assert graph.has_branch(1, 2)
        assert graph.has_branch(2, 3)

        with graph.tmp_remove_branches([(1, 2), (2, 3)]):
            assert not graph.has_branch(1, 2)
            assert not graph.has_branch(2, 3)

        assert graph == graph_with_2_routes
        assert graph.has_branch(1, 2)
        assert graph.has_branch(2, 3)

    def test_tmp_remove_branches_non_existent_branch_keeps_graph_as_is(self, graph_with_2_routes: BaseGraphModel):
        graph = deepcopy(graph_with_2_routes)

        # If we remove a branch and then a non-existing branch, we should raise an error.
        with (
            pytest.raises(MissingBranchError, match="Branch between nodes 1 and 4 does NOT exist"),
            graph.tmp_remove_branches([(1, 2), (1, 4)]),
        ):
            pass

        # And the graph should still be the same as the original afterwards.
        assert graph == graph_with_2_routes


def test_get_components(graph_with_2_routes: BaseGraphModel):
    graph = graph_with_2_routes
    graph.add_node(99)
    graph.add_node(100)

    components = graph.get_components()

    assert len(components) == 3
    assert set(components[0]) == {1, 2, 3, 4, 5}
    assert set(components[1]) == {99}
    assert set(components[2]) == {100}


def test_get_components_with_tmp_removed_substation_nodes(graph_with_2_routes):
    graph = graph_with_2_routes
    graph.add_node(99)
    graph.add_branch(1, 99)
    substation_nodes = np.array([1])

    with graph.tmp_remove_nodes(substation_nodes):
        components = graph.get_components()

    assert len(components) == 3
    assert set(components[0]) == {2, 3}
    assert set(components[1]) == {4, 5}
    assert set(components[2]) == {99}


class TestPathMethods:
    def test_get_shortest_path(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        path = graph.get_shortest_path(1, 3)
        assert path == ([1, 2, 3], 2)

    def test_shortest_path_on_circular_network(self, graph_with_5_nodes: BaseGraphModel):
        graph_with_5_nodes.add_branch(1, 2)
        graph_with_5_nodes.add_branch(2, 3)

        path, length = graph_with_5_nodes.get_shortest_path(1, 3)

        assert path == [1, 2, 3]
        assert length == 2

        path, length = graph_with_5_nodes.get_shortest_path(1, 1)
        assert path == [1]
        assert length == 0

    def test_shortest_path_no_path(self, graph_with_5_nodes: BaseGraphModel):
        graph_with_5_nodes.add_branch(1, 2)
        graph_with_5_nodes.add_branch(3, 4)
        graph_with_5_nodes.add_branch(4, 5)

        with pytest.raises(NoPathBetweenNodes):
            graph_with_5_nodes.get_shortest_path(1, 5)

    def test_all_paths_on_circular_network(self, graph_with_5_nodes: BaseGraphModel):
        graph_with_5_nodes.add_branch(1, 2)
        graph_with_5_nodes.add_branch(2, 3)
        graph_with_5_nodes.add_branch(3, 4)
        graph_with_5_nodes.add_branch(4, 5)
        graph_with_5_nodes.add_branch(5, 1)

        paths = graph_with_5_nodes.get_all_paths(1, 3)

        assert len(paths) == 2
        assert [1, 2, 3] in paths
        assert [1, 5, 4, 3] in paths

    def test_all_paths_no_path(self, graph_with_5_nodes: BaseGraphModel):
        path = graph_with_5_nodes.get_all_paths(1, 2)

        assert path == []


class TestFindFundamentalCycles:
    @pytest.mark.parametrize(
        ("additional_edges", "nodes_in_cycles"),
        [
            ([], set()),
            ([(2, 5)], {1, 2, 5}),
            ([(1, 2)], {1, 2}),
            ([(1, 2), (1, 2)], {1, 2}),
            ([(2, 4)], {1, 2, 4, 5}),
            ([(1, 5), (3, 5)], {1, 2, 3, 5}),
        ],
    )
    def test_find_fundamental_cycles(
        self, graph_with_2_routes: BaseGraphModel, additional_edges: list[tuple[int, int]], nodes_in_cycles: set[int]
    ):
        graph = graph_with_2_routes
        for u, v in additional_edges:
            graph.add_branch(u, v)

        result = graph.find_fundamental_cycles()
        assert len(result) == len(set(additional_edges))
        for node_path in result:
            assert node_path[0] == node_path[-1]
            assert len(node_path) == len(set(node_path)) + 1
            assert all(node in nodes_in_cycles for node in node_path)

    def test_find_fundamental_cycles_multiple_trees(self, graph: BaseGraphModel):
        """The following graph contains 2 unconnected subgraphs of 4 nodes each.
        Both subgraphs contain a cycle.
        Visual representation:
            Subgraph 1:
                1 -- 2
                |    |
                4 -- 3
            Subgraph 2:
            5 - 6 -- 7
                |    |
                '--- 8
        """
        edges = [(1, 2), (2, 3), (3, 4), (1, 4), (5, 6), (6, 7), (6, 8), (7, 8)]
        for _id in range(1, 9):
            graph.add_node(_id)
        for u, v in edges:
            graph.add_branch(u, v)

        # The MST is not unique, so the node paths can be in any order.
        # For example: [1,2,3,4,1] and [4,3,2,1,4] are both valid return values.
        # We do know exactly which nodes are in the cycle and that the first and last node are the same.
        result = graph.find_fundamental_cycles()
        result_as_sets = {frozenset(nodes) for nodes in result}
        assert len(result) == 2
        assert frozenset([1, 2, 3, 4]) in result_as_sets
        assert frozenset([6, 7, 8]) in result_as_sets
        assert result[0][0] == result[0][-1]
        assert result[1][0] == result[1][-1]


class TestGetConnected:
    def test_get_connected_exclusive(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        connected_nodes = graph.get_connected(node_id=1)

        assert {2, 5, 3, 4} == set(connected_nodes)
        assert set(connected_nodes[:2]) == {2, 5}
        assert set(connected_nodes[2:]) == {3, 4}

    def test_get_connected_inclusive(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes

        connected_nodes = graph.get_connected(node_id=1, inclusive=True)

        assert {1, 2, 3, 4, 5} == set(connected_nodes)

    def test_get_connected_with_unconnected_route(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        graph.add_node(9)
        graph.add_node(10)
        graph.add_node(11)
        graph.add_branch(9, 10)  # Route 3 - unconnected
        graph.add_branch(10, 11)  # Route 3 - unconnected

        connected_nodes = graph.get_connected(node_id=1, inclusive=True)
        assert {1, 2, 3, 4, 5} == set(connected_nodes)

        connected_nodes = graph.get_connected(node_id=9, inclusive=True)
        assert {9, 10, 11} == set(connected_nodes)

    def test_get_connected_ignore_single_node(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        connected_nodes = graph.get_connected(node_id=1, nodes_to_ignore=[4])

        assert {2, 3, 5} == set(connected_nodes)

    def test_get_connected_ignore_multiple_nodes(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        connected_nodes = graph.get_connected(node_id=1, nodes_to_ignore=[2, 4])

        assert {5} == set(connected_nodes)


class TestFindFirstConnected:
    def test_find_first_connected(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        assert graph.find_first_connected(1, candidate_node_ids=[2, 3, 4]) == 2

    def test_find_first_connected_same_node(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        with pytest.raises(ValueError, match="node_id cannot be in candidate_node_ids"):
            graph.find_first_connected(1, candidate_node_ids=[1, 3, 5])

    def test_find_first_connected_no_match(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        graph.add_node(99)
        with pytest.raises(MissingNodeError):
            graph.find_first_connected(1, candidate_node_ids=[99])


class TestDeepcopy:
    @pytest.fixture
    def graph_with_2_nodes_and_branch(self) -> GraphModelWithExtraState:
        graph = GraphModelWithExtraState()
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)
        return graph

    def test_graph_changes_after_deepcopy_are_independent(
        self, graph_with_2_nodes_and_branch: GraphModelWithExtraState
    ):
        graph = graph_with_2_nodes_and_branch

        # When I deepcopy the graph and add a node and branch to the copy
        copied_graph = deepcopy(graph)
        copied_graph.add_node(3)
        copied_graph.add_branch(2, 3)

        # Then we expect the copy to contain the new node and branch
        assert copied_graph._graph.num_nodes() == 3
        assert copied_graph._graph.num_edges() == 2
        assert 3 in copied_graph.external_ids
        assert copied_graph.has_branch(2, 3)

        # And we expect the original graph to remain unchanged
        assert copied_graph._graph is not graph._graph
        assert graph._graph.num_nodes() == 2
        assert graph._graph.num_edges() == 1
        assert 3 not in graph.external_ids
        assert not graph.has_branch(2, 3)

    def test_deepcopy_copies_subclass_attributes(self, graph_with_2_nodes_and_branch: GraphModelWithExtraState):
        graph = graph_with_2_nodes_and_branch
        graph._three_winding_nodes.add((1, 2, 3))

        # When I deepcopy the graph
        copied_graph = deepcopy(graph)

        # Then we expect the subclass and all its attributes to be copied independently
        assert isinstance(copied_graph, GraphModelWithExtraState)
        assert copied_graph._graph is not graph._graph
        assert copied_graph == graph
        assert copied_graph._internal_to_external is not graph._internal_to_external
        assert copied_graph._internal_to_external == graph._internal_to_external
        assert copied_graph._external_to_internal is not graph._external_to_internal
        assert copied_graph._external_to_internal == graph._external_to_internal
        assert copied_graph._three_winding_nodes is not graph._three_winding_nodes
        assert copied_graph._three_winding_nodes == graph._three_winding_nodes
        assert copied_graph.extra_state is not graph.extra_state
        assert copied_graph.extra_state == graph.extra_state

        # Then we expect the self-reference to resolve to the copied graph.
        assert copied_graph.owner is copied_graph

        # When I mutate the copied state
        copied_graph.extra_state.append(2)
        copied_graph._three_winding_nodes.add((3, 4, 5))

        # Then we expect the original state to remain unchanged
        assert graph.extra_state == [1]
        assert (3, 4, 5) not in graph._three_winding_nodes

    @pytest.mark.parametrize(
        "attribute", ["_graph", "_internal_to_external", "_external_to_internal", "_three_winding_nodes"]
    )
    def test_deepcopy_preserves_shared_attributes(
        self, graph_with_2_nodes_and_branch: GraphModelWithExtraState, attribute: str
    ):
        graph = graph_with_2_nodes_and_branch
        value = getattr(graph, attribute)

        # When I deepcopy an attribute before its owning graph in the same operation
        copied_value, copied_graph = deepcopy((value, graph))

        # Then we expect the graph to reuse that attribute's copy from the memo
        assert copied_value is not value
        assert getattr(copied_graph, attribute) is copied_value


class TestEq:
    def test_eq(self, graph_with_2_routes: BaseGraphModel):
        copied_graph = deepcopy(graph_with_2_routes)
        assert graph_with_2_routes == copied_graph

    def test_correct_handling_of_undirected_branches(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        graph.add_node(100)
        copied_graph = deepcopy(graph)

        # Add the same branch, but with different order of from/to
        graph.add_branch(1, 100)
        copied_graph.add_branch(100, 1)

        # Should still return True, since the topology is the same.
        assert graph == copied_graph

    def test_inequality_different_nodes(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        graph.add_node(100)

        copied_graph = deepcopy(graph)
        copied_graph.add_node(101)

        assert graph != copied_graph

    def test_inequality_extra_duplicate_branches(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        copied_graph = deepcopy(graph)

        # This branch already exists, the eq should notice the double branch between 1 and 2
        # as different to a single connection between 1 and 2 in the copied graph.
        graph.add_branch(1, 2)

        assert graph != copied_graph

    def test_inequality_active_graph(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        graph.active_only = True

        copied_graph = deepcopy(graph)
        copied_graph.active_only = False

        assert graph != copied_graph

    def test_inequality_different_type(self, graph_with_2_routes: BaseGraphModel):
        graph = graph_with_2_routes
        assert graph != "not a graph"

    def test_has_parallel_edges(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)
        assert not graph.has_parallel_edges()
        graph.add_branch(1, 2)
        assert graph.has_parallel_edges()

    def test_has_parallel_edges_reversed(self, graph: BaseGraphModel):
        graph.add_node(1)
        graph.add_node(2)
        graph.add_branch(1, 2)
        assert not graph.has_parallel_edges()
        graph.add_branch(2, 1)
        assert graph.has_parallel_edges()


class TestBfsSearch:
    @pytest.mark.parametrize(
        ("source", "expected"),
        [
            pytest.param(1, {1: None, 5: 1, 2: 1, 4: 5, 3: 2}, id="source: 1"),
            pytest.param({1}, {1: None, 5: 1, 2: 1, 4: 5, 3: 2}, id="source {1}"),
            pytest.param([1, 2], {1: None, 5: 1, 2: 1, 4: 5, 3: 2}, id="source [1,2]"),
            pytest.param([2, 1], {2: None, 3: 2, 1: 2, 5: 1, 4: 5}, id="source [2,1]"),
            pytest.param({}, {}, id="empty source"),
        ],
    )
    def test_bfs(self, graph_with_2_routes, source, expected):
        assert graph_with_2_routes.bfs(source) == expected

    def test_bfs_non_existing_node(self, graph_with_2_routes):
        with pytest.raises(MissingNodeError, match="External node id '10' does NOT exist"):
            assert graph_with_2_routes.bfs(10)

    def test_second_source_in_different_component(self, graph_with_2_routes):
        graph_with_2_routes.add_node(8)
        assert graph_with_2_routes.bfs([1, 8]) == {1: None, 5: 1, 2: 1, 4: 5, 3: 2, 8: None}


class TestDfsSearch:
    @pytest.mark.parametrize(
        ("source", "expected"),
        [
            pytest.param(1, {1: None, 5: 1, 4: 5, 2: 1, 3: 2}, id="source: 1"),
            pytest.param({1}, {1: None, 5: 1, 4: 5, 2: 1, 3: 2}, id="source {1}"),
            pytest.param([1, 2], {1: None, 5: 1, 4: 5, 2: 1, 3: 2}, id="source [1,2]"),
            pytest.param([2, 1], {2: None, 3: 2, 1: 2, 5: 1, 4: 5}, id="source [2,1]"),
            pytest.param({}, {}, id="empty source"),
        ],
    )
    def test_dfs(self, graph_with_2_routes, source, expected):
        assert graph_with_2_routes.dfs(source) == expected

    def test_dfs_non_existing_node(self, graph_with_2_routes):
        with pytest.raises(MissingNodeError, match="External node id '10' does NOT exist"):
            assert graph_with_2_routes.dfs(10)

    def test_second_source_in_different_component(self, graph_with_2_routes):
        graph_with_2_routes.add_node(8)
        assert graph_with_2_routes.dfs([1, 8]) == {1: None, 5: 1, 4: 5, 2: 1, 3: 2, 8: None}
