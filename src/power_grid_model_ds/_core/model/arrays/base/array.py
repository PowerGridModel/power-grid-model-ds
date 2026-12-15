# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

from abc import ABC
from collections import namedtuple
from collections.abc import Iterable
from copy import copy
from functools import lru_cache
from typing import Any, ClassVar, Literal, TypeVar, get_args, get_origin, overload

import numpy as np
from numpy.typing import ArrayLike, NDArray

from power_grid_model_ds._core.model.arrays.base._build import build_array
from power_grid_model_ds._core.model.arrays.base._filters import apply_exclude, apply_filter, apply_get, get_filter_mask
from power_grid_model_ds._core.model.arrays.base._modify import check_ids, re_order, update_by_id
from power_grid_model_ds._core.model.arrays.base._optional import pd
from power_grid_model_ds._core.model.arrays.base._string import convert_array_to_string
from power_grid_model_ds._core.model.arrays.base.errors import ArrayDefinitionError
from power_grid_model_ds._core.model.constants import EMPTY_ID, empty
from power_grid_model_ds._core.utils.misc import (
    array_equal_with_nan,
    combine_attribute_from_parent_classes,
    get_public_annotations,
)

# pylint: disable=missing-function-docstring, too-many-public-methods

_RESERVED_COLUMN_NAMES: set = set(dir(np.array([]))).union({"data"})
_DEFAULT_STR_LENGTH: int = 50
_MAX_DATA_SIZE: int = 3

Column = NDArray

Self = TypeVar("Self", bound="FancyArray")


def _get_dtype(type_def):
    """Extract the scalar dtype and optional shape from a NumPy array annotation.

    NumPy versions before 2.5 represent an array annotation as
    ``(tuple[Any, ...], np.dtype[dtype])``. Starting with NumPy 2.5, the
    representation is ``(dtype,)``. ``NDArray3`` adds a ``Literal[3]`` around
    either representation.
    """
    type_args = get_args(type_def)
    shape = None

    # NDArray3 wraps the NumPy array annotation in Literal[3] on all supported versions.
    if len(type_args) == 2 and get_origin(type_args[1]) is Literal:  # noqa: PLR2004
        type_def = type_args[0]
        shape = get_args(type_args[1])[0]

    type_args = get_args(type_def)
    # NumPy 2.5 and later expose the scalar dtype directly.
    if len(type_args) == 1:
        dtype = type_args[0]
    # NumPy versions before 2.5 expose the shape and np.dtype separately.
    # This path is covered by the CI NumPy <2.5 job, but not by local coverage.
    elif len(type_args) == 2 and get_origin(type_args[1]) is np.dtype:  # pragma: no cover  # noqa: PLR2004
        dtype = get_args(type_args[1])[0]
    else:
        raise ValueError(f"dtype {type_def} not understood or supported")

    return (dtype, shape) if shape is not None else dtype


class FancyArray(ABC):  # noqa: B024
    """Base class for all arrays.

    You can create your own array by subclassing FancyArray.
    Array-columns can be defined by adding class attributes with the column name and the numpy dtype.

    Example:
        >>> class MyArray(FancyArray):
        >>>     id: NDArray[np.int64]
        >>>     name: NDArray[np.str_]
        >>>     value: NDArray[np.float64]

    Note on default values:
        Default values for columns can be defined by adding a class attribute _defaults,
        which is a dictionary mapping column names to their default values.
        The _defaults attribute is inherited by child classes.

    Note on string columns:
        The default length for string columns is stored in _DEFAULT_STR_LENGTH.
        To change this, you can set the _str_lengths class attribute.
        The _str_lengths attribute is inherited by child classes.

    Note on id columns:
        Columns that contain ids or reference ids (e.g., 'id', 'from_node', etc.) should be defined in the _id_columns
        class attribute to ensure correct functionality of certain grid helper methods (e.g. grid.merge).
        The _id_columns attribute is inherited and combined with those of the parent classes.

    Note on removal priority:
        Lower _removal_priority values are processed before higher values when removing dependent arrays.

    Example:
        >>> class MyArray(FancyArray):
        >>>     name: NDArray[np.str_]
        >>>     _str_lengths = {"name": 100}

    Extra note on string-columns:
        Where possible, it is recommended use IntEnum's instead of string-columns to reduce memory usage.
    """

    _data: NDArray = np.ndarray([])
    _defaults: ClassVar[dict[str, Any]] = {}
    _str_lengths: ClassVar[dict[str, int]] = {}
    _id_columns: ClassVar[set[str]] = set()
    _removal_priority: ClassVar[int] = 1000

    def __init__(self, *args, data: NDArray | None = None, **kwargs):
        if data is None:
            self._data = build_array(*args, dtype=self.get_dtype(), defaults=self.get_defaults(), **kwargs)
        else:
            self._data = data

    @property
    def data(self) -> NDArray:
        return self._data

    @classmethod
    @lru_cache
    def get_defaults(cls) -> dict[str, Any]:
        return combine_attribute_from_parent_classes(cls, "_defaults", attribute_type=dict)

    @classmethod
    @lru_cache
    def get_id_columns(cls) -> set[str]:
        return combine_attribute_from_parent_classes(cls, "_id_columns", attribute_type=set)

    @classmethod
    @lru_cache
    def get_dtype(cls):
        annotations = get_public_annotations(cls)
        str_lengths = combine_attribute_from_parent_classes(cls, "_str_lengths", dict)
        dtypes = {}

        for name, type_def in annotations.items():
            dtypes[name] = _get_dtype(type_def)

        if not dtypes:
            raise ArrayDefinitionError("Array has no defined Columns")
        if reserved := set(dtypes.keys()) & _RESERVED_COLUMN_NAMES:
            raise ArrayDefinitionError(f"Columns cannot be reserved names: {reserved}")

        dtype_list = []
        for name, dtype in dtypes.items():
            if dtype is np.str_:
                string_length = str_lengths.get(name, _DEFAULT_STR_LENGTH)
                dtype_list.append((name, np.dtype(f"U{string_length}")))
            elif dtype is tuple:
                dtype_list.append((name, *dtype))
            else:
                dtype_list.append((name, dtype))
        return np.dtype(dtype_list)

    def __repr__(self) -> str:
        try:
            data = self.data
            if data.size > _MAX_DATA_SIZE:
                return f"{self.__class__.__name__}([{data[:3]}]... + {data.size - 3} more rows)"
            return f"{self.__class__.__name__}([{data}])"
        except AttributeError:
            return self.__class__.__name__ + "()"

    def __str__(self) -> str:
        return self.as_table()

    def __len__(self) -> int:
        return len(self._data)

    def __iter__(self):
        for record in self._data:
            yield self.__class__(data=np.array([record]))

    def __getattr__(self: Self, attr):
        if attr == "__array_interface__":
            # prevent unintended usage of numpy functions. np.unique/np.sort give wrong results.
            raise TypeError(
                "Cannot use numpy functions directly on FancyArray. "
                "Instead, you can use (fancypy) fp.unique/fp.sort or np.unique/np.sort on array.data"
            )
        if attr.startswith("__"):  # prevent unintended usage of numpy magic methods
            raise AttributeError(f"Cannot get attribute {attr} on {self.__class__.__name__}")

        if attr in self.get_dtype().names:
            return self._data[attr]
        return getattr(self._data, attr)

    def __setattr__(self: Self, attr: str, value: object) -> None:
        if attr in ["_data", "_defaults"]:
            super().__setattr__(attr, value)
            return
        try:
            self._data[attr] = value  # type: ignore[call-overload]
        except (AttributeError, ValueError) as error:
            raise AttributeError(f"Cannot set attribute {attr} on {self.__class__.__name__}") from error

    @overload
    def __getitem__(
        self: Self, item: slice | int | NDArray[np.bool_] | list[bool] | NDArray[np.int_] | list[int]
    ) -> Self: ...

    @overload
    def __getitem__(self, item: str | NDArray[np.str_] | list[str]) -> NDArray[Any]: ...

    def __getitem__(self, item):
        if isinstance(item, slice | int):
            new_data = self._data[item]
            if new_data.shape == ():
                new_data = np.array([new_data])
            return self.__class__(data=new_data)
        if isinstance(item, str):
            return self._data[item]
        if (isinstance(item, np.ndarray) and item.size == 0) or (isinstance(item, list | tuple) and len(item) == 0):
            return self.__class__(data=self._data[[]])
        if isinstance(item, list | np.ndarray):
            item_array = np.array(item)
            if item_array.dtype == np.bool_ or np.issubdtype(item_array.dtype, np.int_):
                return self.__class__(data=self._data[item_array])
            if np.issubdtype(item_array.dtype, np.str_):
                return self._data[item_array.tolist()]
        raise NotImplementedError(
            f"FancyArray[{type(item).__name__}] is not supported. Try FancyArray.data[{type(item).__name__}] instead."
        )

    def __setitem__(self: Self, key, value):
        if isinstance(value, FancyArray):
            value = value.data
        return self._data.__setitem__(key, value)

    def __contains__(self: Self, item: Self) -> bool:
        if isinstance(item, FancyArray):
            return item.data in self._data
        return False

    def __hash__(self):
        return hash(f"{self.__class__} {self}")

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return False
        return array_equal_with_nan(self._data, other._data)

    def __copy__(self):
        return self.__class__(data=copy(self._data))

    def copy(self):
        """Return a copy of this array including its data"""
        return copy(self)

    @classmethod
    def zeros(cls: type[Self], num: int, empty_id: bool = True) -> Self:
        """Construct an array filled with zeros.

        If 'empty_id' is True, the 'id' column will be filled with EMPTY_ID values.
        """
        dtype = cls.get_dtype()
        zeros_array = np.zeros(num, dtype=dtype)
        if empty_id and "id" in dtype.names:
            zeros_array["id"] = EMPTY_ID  # type: ignore[call-overload]
        return cls(data=zeros_array)

    @classmethod
    def empty(cls: type[Self], num: int, use_defaults: bool = True) -> Self:
        """Construct an array filled with 'empty' values.

        'empty' values differs per dtype:
            string: "" (empty string)
            float: np.nan
            integer: minimum value

        if 'use_defaults' is True, the default values will be used instead where possible.
        """
        array_dtype = cls.get_dtype()
        array = np.zeros(num, dtype=array_dtype)

        defaults = cls.get_defaults()
        for column in array_dtype.names:
            if use_defaults and column in defaults and defaults[column] is not empty:
                array[column] = defaults[column]
            else:
                array[column] = empty(array_dtype[column])
        return cls(data=array)

    def is_empty(self, column: str) -> NDArray[np.bool_]:
        """Check if a column is filled with 'empty' values."""
        empty_value = self.get_empty_value(column)
        if isinstance(empty_value, float) and np.isnan(empty_value):
            return np.isnan(self._data[column])
        return np.isin(self._data[column], empty_value)

    def get_empty_value(self, column: str) -> float | int | str | bool:
        array_dtype = self.get_dtype()
        return empty(array_dtype[column])

    def set_empty(self, column: str):
        """Set a column to its 'empty' value."""
        array_dtype = self.get_dtype()
        self._data[column] = empty(array_dtype[column])  # type: ignore[call-overload]

    @property
    def columns(self) -> list[str]:
        return list(self.get_dtype().names)

    @property
    def record(self):
        """Return a named tuple of the first record in the array."""
        if self.size != 1:
            raise ValueError(f"Cannot return record of array with size {self.size}")

        class_name = self.__class__.__name__
        tpl_cls = namedtuple(f"{class_name}Record", self.dtype.names)
        if isinstance(self._data, np.void):
            return tpl_cls(*self._data)
        return tpl_cls(*self._data[0])

    @property
    def size(self) -> int:
        return self._data.size

    def filter(
        self: Self,
        *args: int | Iterable[int] | np.ndarray,
        mode_: Literal["AND", "OR"] = "AND",
        **kwargs: Any | list[Any] | np.ndarray,
    ) -> Self:
        return self.__class__(data=apply_filter(*args, array=self._data, mode_=mode_, **kwargs))

    def exclude(
        self: Self,
        *args: int | Iterable[int] | np.ndarray,
        mode_: Literal["AND", "OR"] = "AND",
        **kwargs: Any | list[Any] | np.ndarray,
    ) -> Self:
        return self.__class__(data=apply_exclude(*args, array=self._data, mode_=mode_, **kwargs))

    def get(
        self: Self,
        *args: int | Iterable[int] | np.ndarray,
        mode_: Literal["AND", "OR"] = "AND",
        **kwargs: Any | list[Any] | np.ndarray,
    ) -> Self:
        return self.__class__(data=apply_get(*args, array=self._data, mode_=mode_, **kwargs))

    def filter_mask(
        self,
        *args: int | Iterable[int] | np.ndarray,
        mode_: Literal["AND", "OR"] = "AND",
        **kwargs: Any | list[Any] | np.ndarray,
    ) -> np.ndarray:
        return get_filter_mask(*args, array=self._data, mode_=mode_, **kwargs)

    def exclude_mask(
        self,
        *args: int | Iterable[int] | np.ndarray,
        mode_: Literal["AND", "OR"] = "AND",
        **kwargs: Any | list[Any] | np.ndarray,
    ) -> np.ndarray:
        return ~get_filter_mask(*args, array=self._data, mode_=mode_, **kwargs)

    def re_order(self: Self, new_order: ArrayLike, column: str = "id") -> Self:
        return self.__class__(data=re_order(self._data, new_order, column=column))

    def update_by_id(self, ids: ArrayLike, allow_missing: bool = False, **kwargs) -> None:
        try:
            _ = update_by_id(self._data, ids, allow_missing, **kwargs)
        except ValueError as error:
            raise ValueError(f"Cannot update {self.__class__.__name__}. {error}") from error

    def get_updated_by_id(self: Self, ids: ArrayLike, allow_missing: bool = False, **kwargs) -> Self:
        try:
            mask = update_by_id(self._data, ids, allow_missing, **kwargs)
            return self.__class__(data=self._data[mask])
        except ValueError as error:
            raise ValueError(f"Cannot update {self.__class__.__name__}. {error}") from error

    def check_ids(self, return_duplicates: bool = False) -> NDArray | None:
        return check_ids(self._data, return_duplicates=return_duplicates)

    def as_table(self, column_width: int | str = "auto", rows: int = 10) -> str:
        return convert_array_to_string(self, column_width=column_width, rows=rows)

    def as_df(self):
        """Convert to pandas DataFrame"""
        if pd is None:
            raise ImportError("pandas is not installed")
        return pd.DataFrame(self._data)

    @classmethod
    def from_similar(cls: type[Self], other: FancyArray) -> Self:
        """Create an instance from another array.

        The other array can be an extended or simpler version of the current array.
        If the other array is a simpler version, default values are required for the missing columns
        in the current array.
        """
        other_columns = list(other.dtype.names)

        self_dtype = cls.get_dtype()
        self_columns = list(self_dtype.names)
        matching_columns_set = set(self_columns).intersection(other_columns)
        if set(self_columns).issubset(matching_columns_set):
            matching_columns_list = [col for col in self_columns if col in matching_columns_set]
            return cls(data=np.array(other[matching_columns_list], dtype=self_dtype))
        return cls(**{col: getattr(other, col) for col in matching_columns_set})
