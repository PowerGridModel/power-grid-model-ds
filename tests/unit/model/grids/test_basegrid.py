# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Tests for annotation-based base grids."""

import pytest

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.graphs.container import GraphContainer
from power_grid_model_ds._core.model.grids.basegrid import BaseGrid
from power_grid_model_ds.arrays import (
    LineArray,
    NodeArray,
    SourceArray,
    TransformerArray,
    TransformerTapRegulatorArray,
)


class MinimalGrid(BaseGrid):
    node: NodeArray
    line: LineArray


class ExtendedMinimalGrid(MinimalGrid):
    source: SourceArray


class GraphEnabledGrid(MinimalGrid):
    graphs: GraphContainer


class AmbiguousGrid(BaseGrid):
    first_node: NodeArray
    second_node: NodeArray


class MultiArrayGrid(BaseGrid):
    node: NodeArray
    transformer: TransformerArray
    transformer_tap_regulator: TransformerTapRegulatorArray


def test_base_grid_only_initializes_declared_arrays():
    grid = MinimalGrid.empty()
    assert isinstance(grid.node, NodeArray)
    assert isinstance(grid.line, LineArray)
    assert not hasattr(grid, "source")
    assert not hasattr(grid, "graphs")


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
    with pytest.raises(TypeError, match="Unknown fields for MinimalGrid: source"):
        MinimalGrid(source=SourceArray())


def test_base_grid_rejects_a_different_array_type():
    with pytest.raises(TypeError, match="Expected node to be NodeArray, got LineArray"):
        MinimalGrid(node=LineArray())


class TestGridAdd:
    def test_infers_array_field_from_positional_array(self):
        grid = MinimalGrid.empty()
        nodes = NodeArray.empty(2)

        grid.add(nodes)

        assert len(grid.node) == 2

    def test_accepts_explicit_field_name(self):
        grid = MinimalGrid.empty()
        lines = LineArray.empty(1)
        grid.add(line=lines)
        assert len(grid.line) == 1

    def test_updates_graphs_when_grid_exposes_them(self):
        grid = GraphEnabledGrid.empty()
        assert isinstance(grid.graphs, GraphContainer)
        nodes = NodeArray.empty(2)
        nodes.id = [1, 2]

        grid.add(nodes)

        assert grid.graphs.active_graph.nr_nodes == 2
        assert grid.graphs.complete_graph.nr_nodes == 2

    def test_rejects_unknown_field_name(self):
        with pytest.raises(TypeError, match="Unknown array field 'source'"):
            MinimalGrid.empty().add(source=SourceArray())

    def test_rejects_ambiguous_positional_array(self):
        with pytest.raises(TypeError, match="matches multiple fields: first_node, second_node"):
            AmbiguousGrid.empty().add(NodeArray.empty(1))

    def test_rejects_mixed_and_multiple_inputs(self):
        grid = MinimalGrid.empty()
        nodes = NodeArray.empty(1)

        with pytest.raises(TypeError, match="Pass an array positionally or name its field, not both"):
            grid.add(nodes, node=nodes)
        with pytest.raises(TypeError, match="Pass exactly one array"):
            grid.add(node=nodes, line=LineArray.empty(1))
        with pytest.raises(TypeError, match="Pass exactly one array"):
            grid.add(nodes, LineArray.empty(1))


class TestGridRemove:
    def test_removal_priorities(self):
        assert FancyArray._removal_priority == 1000
        assert NodeArray._removal_priority == 1
        assert LineArray._removal_priority == 10
        assert SourceArray._removal_priority == 100

    def test_removes_arrays_in_priority_order(self, monkeypatch):
        removal_order: list[type[FancyArray]] = []
        original_filter_mask = FancyArray.filter_mask

        def record_filter_mask(array: FancyArray, *args, **kwargs):
            removal_order.append(type(array))
            return original_filter_mask(array, *args, **kwargs)

        monkeypatch.setattr(FancyArray, "filter_mask", record_filter_mask)

        nodes = NodeArray.empty(1)
        nodes.id = [1]
        lines = LineArray.empty(1)
        lines.id = [10]
        sources = SourceArray.empty(1)
        sources.id = [100]
        grid = ExtendedMinimalGrid(node=nodes, line=lines, source=sources)

        grid.remove([1, 10, 100])

        assert removal_order == [NodeArray, LineArray, SourceArray]

    def test_removes_ids_across_declared_arrays(self):
        nodes = NodeArray.empty(2)
        nodes.id = [1, 2]
        transformers = TransformerArray.empty(1)
        transformers.id = [10]
        tap_regulators = TransformerTapRegulatorArray.empty(1)
        tap_regulators.id = [20]
        grid = MultiArrayGrid(node=nodes, transformer=transformers, transformer_tap_regulator=tap_regulators)

        grid.remove([1, 20])

        assert grid.node.id.tolist() == [2]
        assert grid.transformer.id.tolist() == [10]
        assert grid.transformer_tap_regulator.size == 0

    def test_keeps_records_with_unrequested_ids(self):
        nodes = NodeArray.empty(2)
        nodes.id = [1, 2]
        transformers = TransformerArray.empty(1)
        transformers.id = [10]
        transformers.from_node = [1]
        transformers.to_node = [2]
        tap_regulators = TransformerTapRegulatorArray.empty(1)
        tap_regulators.id = [20]
        tap_regulators.regulated_object = [10]
        grid = MultiArrayGrid(node=nodes, transformer=transformers, transformer_tap_regulator=tap_regulators)

        grid.remove([20])

        assert grid.node.id.tolist() == [1, 2]
        assert grid.transformer.id.tolist() == [10]
        assert grid.transformer_tap_regulator.size == 0

    def test_removing_node_id_cascades_to_transformer_and_tap_regulator(self):
        nodes = NodeArray.empty(2)
        nodes.id = [1, 2]
        transformers = TransformerArray.empty(1)
        transformers.id = [10]
        transformers.from_node = [1]
        transformers.to_node = [2]
        tap_regulators = TransformerTapRegulatorArray.empty(1)
        tap_regulators.id = [20]
        tap_regulators.regulated_object = [10]
        grid = MultiArrayGrid(node=nodes, transformer=transformers, transformer_tap_regulator=tap_regulators)

        grid.remove([1])

        assert grid.node.id.tolist() == [2]
        assert grid.transformer.size == 0
        assert grid.transformer_tap_regulator.size == 0

    def test_rejects_empty_ids(self):
        nodes = NodeArray.empty(1)
        with pytest.raises(ValueError, match="Cannot remove records with empty IDs"):
            MinimalGrid.empty().remove(nodes.id.tolist())
