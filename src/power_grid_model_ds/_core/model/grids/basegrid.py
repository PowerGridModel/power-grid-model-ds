# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Annotation-based base grid class."""

from typing import ClassVar, Self, dataclass_transform, get_type_hints

from power_grid_model_ds import Grid
from power_grid_model_ds._core import fancypy as fp
from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.constants import EMPTY_ID
from power_grid_model_ds._core.model.graphs.container import GraphContainer, HasGraphs, add_to_graph


@dataclass_transform(kw_only_default=True)
class BaseGrid:
    """Base class for grids whose arrays are declared by subclass annotations."""

    _array_types: ClassVar[dict[str, type[FancyArray]]] = {}
    _graph_type: ClassVar[type[GraphContainer] | None] = None

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        annotations = get_type_hints(cls)
        cls._array_types = {
            name: array_type
            for name, array_type in annotations.items()
            if isinstance(array_type, type) and issubclass(array_type, FancyArray)
        }
        graph_type = annotations.get("graphs")
        cls._graph_type = (
            graph_type
            if isinstance(graph_type, type) and issubclass(graph_type, GraphContainer)
            else None
        )

    def __init__(self, **attributes: object) -> None:
        unknown_fields = attributes.keys() - self._array_types.keys()
        if self._graph_type is not None:
            unknown_fields.discard("graphs")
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

        if self._graph_type is not None:
            graphs = self._graph_type.empty() if "graphs" not in attributes else attributes["graphs"]
            if not isinstance(graphs, self._graph_type):
                raise TypeError(f"Expected graphs to be {self._graph_type.__name__}, got {type(graphs).__name__}")
            self.graphs = graphs

    @classmethod
    def empty(cls) -> Self:
        """Create a grid with all declared arrays empty."""
        return cls()

    def _resolve_array_input(
        self, args: tuple[FancyArray, ...], named_arrays: dict[str, FancyArray]
    ) -> tuple[str, FancyArray]:
        if args and named_arrays:
            raise TypeError("Pass an array positionally or name its field, not both")
        if len(args) + len(named_arrays) != 1:
            raise TypeError("Pass exactly one array, either positionally or by field name")

        if args:
            array = args[0]
            if not isinstance(array, FancyArray):
                raise TypeError(f"Expected a FancyArray, got {type(array).__name__}")

            matching_fields = [name for name, array_type in self._array_types.items() if isinstance(array, array_type)]
            if not matching_fields:
                raise TypeError(f"No declared array field accepts {type(array).__name__}")
            if len(matching_fields) > 1:
                fields = ", ".join(sorted(matching_fields))
                raise TypeError(f"Array type {type(array).__name__} matches multiple fields: {fields}; name the field")
            name = matching_fields[0]
        else:
            name, array = next(iter(named_arrays.items()))
            array_type = self._array_types.get(name)
            if array_type is None:
                raise TypeError(f"Unknown array field '{name}' for {self.__class__.__name__}")
            if not isinstance(array, array_type):
                raise TypeError(f"Expected {name} to be {array_type.__name__}, got {type(array).__name__}")

        return name, array

    def add(self, *args: FancyArray, **named_arrays: FancyArray) -> None:
        """Add records to a declared array, inferring its field or naming it explicitly."""
        name, array = self._resolve_array_input(args, named_arrays)

        if array.size:
            setattr(self, name, fp.concatenate(getattr(self, name), array))
            if isinstance(self, HasGraphs):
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
            key=lambda item: (item[1]._removal_priority, item[0]),  # noqa: SLF001
        )
        for field, _ in ordered_arrays:
            array = getattr(self, field)
            columns = array.get_id_columns() & set(array.columns)
            if not columns:
                continue

            filters = {column: list(ids_to_remove) for column in columns}
            mask = array.filter_mask(mode_="OR", **filters)
            if not mask.any():
                continue

            removed_ids = set(array.id[mask].tolist()) if "id" in array.columns else set()
            setattr(self, field, array[~mask])
            ids_to_remove.update(removed_ids - ids_to_remove - {EMPTY_ID})
