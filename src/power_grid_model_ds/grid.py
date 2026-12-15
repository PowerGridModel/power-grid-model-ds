# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Annotation-based base grid class."""

from collections.abc import Iterator
from typing import ClassVar, get_origin, get_type_hints

import numpy as np

from power_grid_model_ds._core import fancypy as fp
from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.constants import EMPTY_ID
from power_grid_model_ds._core.model.containers._id_tracker import IdTracker
from power_grid_model_ds._core.model.graphs.container import GraphContainer, HasGraphs, add_to_graph, remove_from_graph
from power_grid_model_ds._core.model.grids.modify import resolve_array_input
from power_grid_model_ds.arrays import IdArray
from power_grid_model_ds.manage_ids import rebuild_ids


class Grid:
    """Base class for grids whose arrays are declared by subclass annotations."""

    __hash__ = None

    _array_types: ClassVar[dict[str, type[FancyArray]]] = {}
    _graph_type: ClassVar[type[GraphContainer] | None] = None
    _attribute_names: ClassVar[set[str]] = set()
    ids: IdTracker

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        annotations = get_type_hints(cls)
        cls._array_types = {
            name: array_type
            for name, array_type in annotations.items()
            if isinstance(array_type, type) and issubclass(array_type, FancyArray)
        }
        cls._attribute_names = {
            name
            for name, attribute_type in annotations.items()
            if name not in cls._array_types
            and name not in {"graphs", "ids"}
            and attribute_type is not ClassVar
            and get_origin(attribute_type) is not ClassVar
        }
        graph_type = annotations.get("graphs")
        cls._graph_type = (
            graph_type if isinstance(graph_type, type) and issubclass(graph_type, GraphContainer) else None
        )

    def __init__(self, **attributes: object) -> None:
        self.ids = IdTracker()
        allowed_fields = self._array_types.keys() | self._attribute_names
        if self._graph_type is not None:
            allowed_fields |= {"graphs"}
        unknown_fields = attributes.keys() - allowed_fields
        if unknown_fields:
            names = ", ".join(sorted(unknown_fields))
            raise TypeError(f"Unknown fields for {self.__class__.__name__}: {names}")

        for name, array_type in self._array_types.items():
            array = array_type() if name not in attributes else attributes[name]
            if array is None:
                raise TypeError(f"Expected {name} to be {array_type.__name__}, got None")
            if isinstance(array, FancyArray) and not isinstance(array, array_type):
                raise TypeError(f"Expected {name} to be {array_type.__name__}, got {type(array).__name__}")
            if not isinstance(array, array_type):
                array = array_type(array)
            setattr(self, name, array)

        for name in self._attribute_names:
            if name in attributes:
                value = attributes[name]
            elif hasattr(type(self), name):
                value = getattr(type(self), name)
            else:
                raise TypeError(f"Missing required attribute {name!r} for {self.__class__.__name__}")
            setattr(self, name, value)

        if self._graph_type is not None:
            graphs = self._graph_type.empty() if "graphs" not in attributes else attributes["graphs"]
            if not isinstance(graphs, self._graph_type):
                raise TypeError(f"Expected graphs to be {self._graph_type.__name__}, got {type(graphs).__name__}")
            self.graphs = graphs
        rebuild_ids(self)

    def __eq__(self, other: object) -> bool:
        if type(self) is not type(other):
            return False
        self_attributes = {name: value for name, value in vars(self).items() if not name.startswith("_")}
        other_attributes = {name: value for name, value in vars(other).items() if not name.startswith("_")}
        return self_attributes == other_attributes

    def all_arrays(self) -> Iterator[FancyArray]:
        """Yield each array declared by this grid class."""
        for field in self._array_types:
            yield getattr(self, field)

    def add(self, *args: FancyArray, check_max_id: bool = True, **named_arrays: FancyArray) -> None:
        """Add records to a declared array, inferring its field or naming it explicitly.

        Args:
            check_max_id: Whether to reject IDs already tracked by the grid.
        """
        name, array = resolve_array_input(self, args, named_arrays)

        if array.size:
            new_ids: set[int] = set()
            max_id: int | None = None
            if "id" in array.columns:
                if np.all(array.id == EMPTY_ID):
                    start = self.ids.max() + 1
                    max_id = start + array.size - 1
                    array.id = np.arange(start, max_id + 1)
                elif np.any(array.id == EMPTY_ID):
                    raise ValueError(f"Cannot add: array contains empty [{EMPTY_ID}] and non-empty ids.")

                new_ids = set(array.id.tolist())
                max_id = max(self.ids.max(), int(array.id.max()))
                if check_max_id and (overlap := self.ids.as_set & new_ids):
                    raise ValueError(f"Cannot add, array contains ids that already exist: {overlap}")

            setattr(self, name, fp.concatenate(getattr(self, name), array))
            self.ids._add(new_ids, max_new_id=max_id)  # noqa: SLF001, pylint: disable=protected-access
            if isinstance(self, HasGraphs) and self.graphs is not None:
                add_to_graph(self.graphs, array)

    def remove(self, ids: list[int]) -> None:
        """Remove matching rows in priority order, cascading their IDs to later arrays."""
        if not ids:
            return
        ids_to_remove = set(ids)
        if EMPTY_ID in ids_to_remove:
            raise ValueError("Cannot remove records with empty IDs")

        ordered_arrays = sorted(
            self._array_types.items(),
            key=lambda item: (item[1]._removal_priority, item[0]),  # noqa: SLF001, pylint: disable=protected-access
        )

        grid_has_graph = isinstance(self, HasGraphs) and self.graphs is not None
        for field, _ in ordered_arrays:
            array = getattr(self, field)
            columns = array.get_id_columns() & set(array.columns)
            if not columns:
                continue

            filters = {column: list(ids_to_remove) for column in columns}
            mask = array.filter_mask(mode_="OR", **filters)
            if not mask.any():
                continue

            removed_array = array[mask]
            removed_ids = set(removed_array.id.tolist()) if isinstance(removed_array, IdArray) else set()
            if grid_has_graph:
                remove_from_graph(self.graphs, removed_array)

            setattr(self, field, array[~mask])
            ids_to_remove.update(removed_ids - ids_to_remove - {EMPTY_ID})

        self.ids._remove(ids_to_remove)  # noqa: SLF001, pylint: disable=protected-access

