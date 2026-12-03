# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Annotation-based base grid class."""

from typing import ClassVar, Self, dataclass_transform, get_type_hints

from power_grid_model_ds._core.model.arrays.base.array import FancyArray


@dataclass_transform(kw_only_default=True)
class BaseGrid:
    """Base class for grids whose arrays are declared by subclass annotations."""

    _array_types: ClassVar[dict[str, type[FancyArray]]] = {}

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        cls._array_types = {
            name: array_type
            for name, array_type in get_type_hints(cls).items()
            if isinstance(array_type, type) and issubclass(array_type, FancyArray)
        }

    def __init__(self, **arrays: object) -> None:
        unknown_arrays = arrays.keys() - self._array_types.keys()
        if unknown_arrays:
            names = ", ".join(sorted(unknown_arrays))
            raise TypeError(f"Unknown arrays for {self.__class__.__name__}: {names}")

        for name, array_type in self._array_types.items():
            array = array_type() if name not in arrays else arrays[name]
            if array is None:
                raise TypeError(f"Expected {name} to be {array_type.__name__}, got None")
            if isinstance(array, FancyArray) and not isinstance(array, array_type):
                raise TypeError(f"Expected {name} to be {array_type.__name__}, got {type(array).__name__}")
            if not isinstance(array, array_type):
                array = array_type(array)
            setattr(self, name, array)

    @classmethod
    def empty(cls) -> Self:
        """Create a grid with all declared arrays empty."""
        return cls()
