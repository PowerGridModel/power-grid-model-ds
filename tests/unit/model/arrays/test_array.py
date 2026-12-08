# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

from copy import copy
from typing import ClassVar

import numpy as np
import pytest
from numpy.testing import assert_array_equal
from numpy.typing import NDArray

from power_grid_model_ds._core import fancypy as fp
from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.constants import EMPTY_ID, empty
from power_grid_model_ds._core.utils.misc import array_equal_with_nan
from power_grid_model_ds.arrays import LineArray, TransformerArray
from tests.conftest import FancyTestArray
from tests.fixtures.arrays import DefaultedCustomLineArray, FancyTestArray3

# pylint: disable=missing-function-docstring


class _DefaultStrLengthArray(FancyArray):
    test_str: NDArray[np.str_]


class _CustomStrLengthArray(FancyArray):
    test_str: NDArray[np.str_]
    _str_lengths: ClassVar = {"test_str": 100}


class _InheritedStrLengthArray(_CustomStrLengthArray):
    extra_string: NDArray[np.str_]
    _str_lengths: ClassVar = {"extra_string": 100}


class _FrozenColumnArray(FancyArray):
    frozen: NDArray[np.bool_]


class TestGetItem:
    def test_getitem_array_one_column(self, fancy_test_array: FancyTestArray):
        assert_array_equal(fancy_test_array["id"], [1, 2, 3])

    def test_getitem_array_multiple_columns(self, fancy_test_array: FancyTestArray):
        columns = ["id", "test_int", "test_float"]
        assert fancy_test_array.data[columns].tolist() == fancy_test_array[columns].tolist()
        assert_array_equal(fancy_test_array[columns].dtype.names, ("id", "test_int", "test_float"))

    def test_getitem_unique_multiple_columns(self, fancy_test_array: FancyTestArray):
        columns = ["id", "test_int", "test_float"]
        assert np.array_equal(np.unique(fancy_test_array[columns]), fancy_test_array[columns])

    def test_getitem_array_index(self, fancy_test_array: FancyTestArray):
        assert fancy_test_array[0].data.tolist() == fancy_test_array.data[0:1].tolist()

    def test_getitem_array_nested_index(self, fancy_test_array: FancyTestArray):
        nested_array = fancy_test_array[0][0][0][0][0][0]
        assert isinstance(nested_array, FancyArray)
        assert nested_array.data.shape == (1,)
        assert nested_array.data.tolist() == fancy_test_array.data[0:1].tolist()

    def test_getitem_array_slice(self, fancy_test_array: FancyTestArray):
        assert fancy_test_array.data[0:2].tolist() == fancy_test_array[0:2].tolist()

    def test_getitem_with_array_mask(self, fancy_test_array: FancyTestArray):
        mask = np.array([True, False, True])
        assert isinstance(fancy_test_array[mask], FancyArray)
        assert np.array_equal(fancy_test_array.data[mask], fancy_test_array[mask].data)

    def test_getitem_with_list_mask(self, fancy_test_array: FancyTestArray):
        mask = [True, False, True]
        assert isinstance(fancy_test_array[mask], FancyArray)
        assert np.array_equal(fancy_test_array.data[mask], fancy_test_array[mask].data)

    def test_getitem_with_tuple_mask(self, fancy_test_array: FancyTestArray):
        # Numpy gives unexpected results with tuple masks. Therefore, we raise NotImplementedError here.
        # e.g: np.array([1,2,3])[(True, False, True)] returns an empty array (array([], shape=(0, 3), dtype=int64)
        mask = (True, False, True)
        with pytest.raises(NotImplementedError):
            fancy_test_array[mask]  # type: ignore[call-overload]

    def test_getitem_with_empty_list_mask(self):
        array = FancyTestArray()
        mask = []
        assert isinstance(array[mask], FancyArray)
        assert np.array_equal(array.data[mask], array[mask].data)


class TestSetItem:
    def test_setitem_with_index(self, fancy_test_array: FancyTestArray):
        fancy_test_array[0] = (9, 9, 9, 9, 9)
        assert fancy_test_array.id.tolist() == [9, 2, 3]

    def test_setitem_with_mask(self, fancy_test_array: FancyTestArray):
        mask = np.array([True, False, True])
        fancy_test_array[mask] = (9, 9, 9, 9, 9)
        assert fancy_test_array.id.tolist() == [9, 2, 9]

    def test_setitem_as_fancy_array_with_mask(self, fancy_test_array: FancyTestArray):
        mask = np.array([True, False, True])
        fancy_test_array[mask] = FancyTestArray.zeros(2)
        assert_array_equal([EMPTY_ID, 2, EMPTY_ID], fancy_test_array.id)

    def test_setitem_as_fancy_array_with_mask_too_large(self, fancy_test_array: FancyTestArray):
        mask = np.array([True, False, True])
        with pytest.raises(
            ValueError,
            match="NumPy boolean array indexing assignment cannot assign 3 input values to the 2 output values"
            " where the mask is true",
        ):
            fancy_test_array[mask] = FancyTestArray.zeros(3)

    def test_set_non_existing_field(self, fancy_test_array: FancyTestArray):
        with pytest.raises(AttributeError):
            fancy_test_array.non_existing_field = 123

    def test_set_callable(self, fancy_test_array: FancyTestArray):
        with pytest.raises(AttributeError):
            fancy_test_array.filter = 123


class TestFreeze:
    def test_freeze_data(self, fancy_test_array: FancyTestArray):
        fancy_test_array.freeze()

        assert not fancy_test_array.data.flags.writeable
        with pytest.raises(ValueError, match="read-only"):
            fancy_test_array.data["test_int"][0] = 123

    def test_unfreeze_data(self, fancy_test_array: FancyTestArray):
        fancy_test_array.freeze()
        fancy_test_array.unfreeze()

        assert fancy_test_array.data.flags.writeable
        fancy_test_array.id[0] = 123
        assert fancy_test_array.id[0] == 123

    def test_freeze_id(self, fancy_test_array: FancyTestArray):
        fancy_test_array.freeze()
        with pytest.raises(ValueError, match="read-only"):
            fancy_test_array.id[0] = 123

    def test_init_frozen(self, fancy_test_array: FancyTestArray):
        array = FancyTestArray(fancy_test_array.data, frozen_=True)

        assert not array.data.flags.writeable
        with pytest.raises(ValueError, match="read-only"):
            array.id[0] = 123

    def test_init_with_frozen_column(self):
        array = _FrozenColumnArray(frozen=[True, False], frozen_=True)

        assert_array_equal(array.frozen, [True, False])
        assert not array.data.flags.writeable

    def test_init_writable_by_default(self, fancy_test_array: FancyTestArray):
        array = FancyTestArray(fancy_test_array.data)

        assert array.data.flags.writeable


class TestEquality:
    def test_array_equal(self, fancy_test_array: FancyTestArray):
        assert fp.array_equal(fancy_test_array, fancy_test_array.copy())

    def test_array_not_equal(self, fancy_test_array: FancyTestArray):
        different_array = fancy_test_array.copy()
        different_array.test_int = 99
        assert not fp.array_equal(fancy_test_array, different_array)

    def test_nan_array_equal(self):
        array1 = FancyTestArray.empty(1)
        array2 = FancyTestArray.empty(1)
        assert fp.array_equal(array1, array2)

    def test_nan_array_equal_without_equal_nan(self):
        array1 = FancyTestArray.empty(1)
        array2 = FancyTestArray.empty(1)
        assert not fp.array_equal(array1, array2, equal_nan=False)

    def test_nan_ndarray3_equal(self):
        array1 = FancyTestArray3.empty(10)
        array2 = FancyTestArray3.empty(10)
        assert fp.array_equal(array1, array2)

    def test_nan_ndarray3_equal_without_equal_nan(self):
        array1 = FancyTestArray3.empty(10)
        array2 = FancyTestArray3.empty(10)
        assert not fp.array_equal(array1, array2, equal_nan=False)


class TestIsEmpty:
    def test_is_empty_float(self):
        array = FancyTestArray.zeros(2)
        array.test_float = [np.nan, 123]
        assert_array_equal(array.is_empty("test_float"), [True, False])

    def test_is_empty_integer(self):
        array = FancyTestArray.zeros(2)
        array.test_int = [empty(np.int64), 123]
        assert_array_equal(array.is_empty("test_int"), [True, False])

    def test_is_empty_string(self):
        array = FancyTestArray.zeros(2)
        array.test_str = ["", "HELLO"]
        assert_array_equal(array.is_empty("test_str"), [True, False])

    def test_is_empty_bool(self):
        array = FancyTestArray.zeros(2)
        array.test_bool = [False, True]
        assert_array_equal(array.is_empty("test_bool"), [True, False])


class TestUnique:
    def test_unique(self, fancy_test_array: FancyTestArray):
        duplicate_array = fp.concatenate(fancy_test_array, fancy_test_array)
        unique_array = fp.unique(duplicate_array)
        assert fp.array_equal(unique_array, fancy_test_array)

    def test_unique_with_nan_values(self, fancy_test_array: FancyTestArray):
        fancy_test_array.test_float = np.nan
        duplicate_array = fp.concatenate(fancy_test_array, fancy_test_array)
        with pytest.raises(NotImplementedError):
            fp.unique(duplicate_array)

    def test_unique_return_inverse(self, fancy_test_array: FancyTestArray):
        duplicate_array = fp.concatenate(fancy_test_array, fancy_test_array)
        unique_array, inverse = fp.unique(duplicate_array, return_inverse=True)
        assert fp.array_equal(unique_array, fancy_test_array)
        assert_array_equal(inverse, [0, 1, 2, 0, 1, 2])

    def test_unique_return_counts_and_inverse(self, fancy_test_array: FancyTestArray):
        duplicate_array = fp.concatenate(fancy_test_array, fancy_test_array)
        unique_array, inverse, counts = fp.unique(duplicate_array, return_counts=True, return_inverse=True)
        assert fp.array_equal(unique_array, fancy_test_array)
        assert_array_equal(counts, [2, 2, 2])
        assert_array_equal(inverse, [0, 1, 2, 0, 1, 2])


class TestNumpyOperations:
    def test_prevent_delete_numpy_attribute(self, fancy_test_array: FancyTestArray):
        with pytest.raises(AttributeError):
            del fancy_test_array.shape  # 'size' is a numpy attribute

    def test_prevent_np_unique_on_fancy_array(self, fancy_test_array: FancyTestArray):
        with pytest.raises(TypeError):
            np.unique(fancy_test_array)

    def test_prevent_np_sort_on_fancy_array(self, fancy_test_array: FancyTestArray):
        with pytest.raises(TypeError):
            np.sort(fancy_test_array)


class TestStringColumns:
    def test_string_column_with_long_value(self):
        array = _DefaultStrLengthArray(test_str=["a" * 100])
        # Test that the string is truncated to _DEFAULT_STRING_LENGTH
        assert_array_equal(array.test_str, ["a" * 50])

    def test_string_column_with_long_value_and_custom_string_length(self):
        array = _CustomStrLengthArray(test_str=["a" * 100])
        assert_array_equal(array.test_str, ["a" * 100])

    def test_string_inherit_string_length(self):
        array = _InheritedStrLengthArray(test_str=["a" * 100], extra_string=["b" * 100])
        assert_array_equal(array.test_str, ["a" * 100])
        assert_array_equal(array.extra_string, ["b" * 100])


def test_get_non_existing_attribute(fancy_test_array: FancyTestArray):
    with pytest.raises(AttributeError):
        # pylint: disable=pointless-statement
        fancy_test_array.non_existing_attribute  # noqa


def test_setattr(fancy_test_array: FancyTestArray):
    assert_array_equal(fancy_test_array.id, [1, 2, 3])
    fancy_test_array.id = [9, 9, 9]

    assert_array_equal(fancy_test_array.id, [9, 9, 9])
    assert_array_equal(fancy_test_array.data["id"], [9, 9, 9])


def test_for_loop(fancy_test_array: FancyTestArray):
    for row in fancy_test_array:
        assert row in fancy_test_array
        assert isinstance(row, FancyTestArray)


def test_contains(fancy_test_array: FancyTestArray):
    assert fancy_test_array[0] in fancy_test_array


def test_non_existing_method(fancy_test_array: FancyTestArray):
    with pytest.raises(AttributeError):
        # pylint: disable=no-member
        fancy_test_array.non_existing_method()


def test_sort(fancy_test_array: FancyTestArray):
    assert_array_equal(fancy_test_array.test_float, [4.0, 4.0, 1.0])
    fancy_test_array.sort(order="test_float")
    assert_array_equal(fancy_test_array.test_float, [1.0, 4.0, 4.0])


def test_copy_function(fancy_test_array: FancyTestArray):
    array_copy = copy(fancy_test_array)
    array_copy.test_int = 123
    assert id(fancy_test_array) != id(array_copy)
    assert fancy_test_array.test_int[0] != array_copy.test_int[0]


def test_copy_method(fancy_test_array: FancyTestArray):
    array_copy = fancy_test_array.copy()
    array_copy.test_int = 123
    assert fancy_test_array.data is not array_copy.data
    assert fancy_test_array.test_int[0] != array_copy.test_int[0]  # type: ignore


def test_shuffle_array(fancy_test_array: FancyTestArray):
    rng = np.random.default_rng(0)
    rng.shuffle(fancy_test_array.data)
    assert_array_equal(fancy_test_array.id, [3, 1, 2])


def test_overflow_value():
    transformer = TransformerArray.empty(1)
    with pytest.raises(OverflowError):
        transformer.tap_min = -167
    assert transformer.tap_min == -128


def test_from_extended_array():
    extended_array = DefaultedCustomLineArray.empty(3)
    extended_array.id = [1, 2, 3]
    extended_array.from_node = [4, 5, 6]
    extended_array.to_node = [7, 8, 9]
    extended_array.from_status = [1, 0, 1]
    extended_array.from_status = [0, 1, 0]

    array = LineArray.from_extended(extended_array)
    assert not isinstance(array, DefaultedCustomLineArray)
    array_equal_with_nan(array.data, extended_array[array.columns])


def test_size(fancy_test_array: FancyTestArray):
    assert fancy_test_array.size == 3
