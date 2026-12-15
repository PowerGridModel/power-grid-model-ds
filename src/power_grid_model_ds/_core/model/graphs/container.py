# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Stores the GraphContainer class"""

import dataclasses
import warnings
from collections.abc import Generator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

import numpy as np

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.arrays.base.errors import RecordDoesNotExist
from power_grid_model_ds._core.model.graphs.models import RustworkxGraphModel
from power_grid_model_ds._core.model.graphs.models.base import BaseGraphModel
from power_grid_model_ds.arrays import Branch3Array, BranchArray, NodeArray

if TYPE_CHECKING:
    from power_grid_model_ds._core.model.grids.base import OldGrid


@dataclass
class GraphContainer:
    """Contains graphs"""

    active: BaseGraphModel
    """The graph containing only active branches."""

    full: BaseGraphModel
    """The graph containing all branches."""

    def __repr__(self) -> str:
        """Summarize graphs with repr outputs from each graph."""
        graph_infos = [f"{field.name}={getattr(self, field.name)!r}" for field in dataclasses.fields(self)]
        return f"{self.__class__.__name__}({', '.join(graph_infos)})"

    @property
    def graph_attributes(self) -> Generator[dataclasses.Field, None, None]:
        """Get all graph attributes of the container.

        Yield:
            BaseGraphModel: The next graph attribute.
        """
        return (field for field in dataclasses.fields(self) if isinstance(getattr(self, field.name), BaseGraphModel))

    @classmethod
    def empty(cls, graph_model: type[BaseGraphModel] = RustworkxGraphModel) -> "GraphContainer":
        """Get empty instance of GraphContainer.

        Args:
            graph_model (type[BaseGraphModel]): The graph model to use. Defaults to RustworkxGraphModel.
              An alternative graph model can be passed as an argument.

        Returns:
            GraphContainer: The empty graph container.
        """

        return cls(
            active=graph_model(active_only=True),
            full=graph_model(active_only=False),
        )

    def add_node_array(self, node_array: NodeArray) -> None:
        """Add a node to all graphs"""
        for field in dataclasses.fields(self):
            graph = getattr(self, field.name)
            graph.add_node_array(node_array=node_array, raise_on_fail=False)

    def add_branch_array(self, branch_array: BranchArray) -> None:
        """Add a branch to all graphs"""
        for field in self.graph_attributes:
            graph = getattr(self, field.name)
            graph.add_branch_array(branch_array=branch_array)

    def add_branch3_array(self, branch3_array: Branch3Array) -> None:
        """Add a branch to all graphs"""
        for field in self.graph_attributes:
            graph = getattr(self, field.name)
            graph.add_branch3_array(branch3_array=branch3_array)

    def delete_node(self, node: NodeArray, raise_on_fail: bool = True) -> None:
        """Remove a node from all graphs"""
        for field in dataclasses.fields(self):
            graph = getattr(self, field.name)
            graph.delete_node_array(node_array=node, raise_on_fail=raise_on_fail)

    def delete_branch(self, branch: BranchArray, raise_on_fail: bool = True) -> None:
        """Remove a branch from all graphs"""
        for field in self.graph_attributes:
            graph = getattr(self, field.name)
            graph.delete_branch_array(branch_array=branch, raise_on_fail=raise_on_fail)

    def delete_branch3(self, branch: Branch3Array, raise_on_fail: bool = True) -> None:
        """Remove a branch from all graphs"""
        for field in self.graph_attributes:
            graph = getattr(self, field.name)
            graph.delete_branch3_array(branch3_array=branch, raise_on_fail=raise_on_fail)

    def make_active(self, branch: BranchArray) -> None:
        """Add branch to all active_only graphs"""

        from_node = branch.from_node.item()
        to_node = branch.to_node.item()
        for field in dataclasses.fields(self):
            graph = getattr(self, field.name)
            if graph.active_only:
                graph.add_branch(from_ext_node_id=from_node, to_ext_node_id=to_node)

    def make_inactive(self, branch: BranchArray) -> None:
        """Remove a branch from all active_only graphs"""

        from_node = branch.from_node.item()
        to_node = branch.to_node.item()
        for field in dataclasses.fields(self):
            graph = getattr(self, field.name)
            if graph.active_only:
                graph.delete_branch(from_ext_node_id=from_node, to_ext_node_id=to_node)

    @classmethod
    def from_arrays(cls, arrays: "OldGrid") -> "GraphContainer":
        """Build from arrays. DEPRECATED: Use .from_grid instead."""
        warnings.warn(
            f"{cls.__name__}.from_arrays is deprecated and will be removed in a future release. "
            f"Use grid.rebuild_graphs() or {cls.__name__}.from_grid(grid) instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        return cls.from_grid(arrays)

    @classmethod
    def from_grid(cls, grid: "OldGrid") -> "GraphContainer":
        """Build from grid"""
        cls._validate_branches(arrays=grid)

        new_container = cls.empty()
        for graph_field in new_container.graph_attributes:
            graph: BaseGraphModel = getattr(new_container, graph_field.name)
            new_graph = graph.from_grid(grid, active_only=graph.active_only)
            setattr(new_container, graph_field.name, new_graph)

        return new_container

    @staticmethod
    def _validate_branches(arrays: "OldGrid") -> None:
        for array in arrays.branch_arrays:
            if any(~np.isin(array.from_node, arrays.node.id)):
                raise RecordDoesNotExist(f"Found invalid .from_node values in {array.__class__.__name__}")
            if any(~np.isin(array.to_node, arrays.node.id)):
                raise RecordDoesNotExist(f"Found invalid .to_node values in {array.__class__.__name__}")

    def _append(self, array: FancyArray) -> None:
        add_to_graph(self, array)


@runtime_checkable
class HasGraphs(Protocol):
    """A grid that exposes a graph container."""

    graphs: GraphContainer


def add_to_graph(graphs: GraphContainer, array: FancyArray) -> None:
    """Update a graph container after adding an array to a grid."""
    if isinstance(array, NodeArray):
        graphs.add_node_array(array)
    elif isinstance(array, BranchArray):
        graphs.add_branch_array(array)
    elif isinstance(array, Branch3Array):
        graphs.add_branch3_array(array)


def remove_from_graph(graphs: GraphContainer, array: FancyArray) -> None:
    """Update a graph container after removing an array from a grid."""
    if isinstance(array, NodeArray):
        graphs.delete_node(array, raise_on_fail=True)
    elif isinstance(array, BranchArray):
        graphs.delete_branch(array, raise_on_fail=False)
    elif isinstance(array, Branch3Array):
        graphs.delete_branch3(array, raise_on_fail=False)
