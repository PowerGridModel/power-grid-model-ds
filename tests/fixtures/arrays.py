# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

from typing import ClassVar

import numpy as np
from numpy._typing import NDArray

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.dtypes.typing import NDArray3
from power_grid_model_ds.arrays import IdArray, LineArray, NodeArray


class FancyTestArray(IdArray):
    """Test array with some attributes"""

    test_int: NDArray[np.int64]
    test_float: NDArray[np.float64]
    test_str: NDArray[np.str_]
    test_bool: NDArray[np.bool_]


class FancyTestArrayWithDefaults(FancyTestArray):
    """Test array with some defaulted attributes"""

    _defaults: ClassVar = {"id": -1, "test_int": 4, "test_float": 4.5, "test_str": "DEFAULT", "test_bool": True}


class FancyTestArray2(FancyArray):
    """Test array with some different attributes"""

    id: NDArray[np.int64]
    test_int: NDArray[np.int64]
    test_float: NDArray[np.float64]
    test_str: NDArray[np.object_]
    test_bool: NDArray[np.bool_]
    test_bool2: NDArray[np.bool_]


class LongColumnNamesArray(FancyArray):
    """Test array with a very long column name"""

    this_is_a_very_long_column_name: NDArray[np.int64]
    this_is_a_very_long_column_name2: NDArray[np.int64]


class NonIdArray(FancyArray):
    """Test array without an id column"""

    test_int: NDArray[np.int64]
    test_float: NDArray[np.float64]
    test_str: NDArray[np.str_]
    test_bool: NDArray[np.bool_]


class ThreePhaseArray(FancyArray):
    """Test array with 3-phase attributes"""

    test_float1: NDArray3[np.float64]
    test_float2: NDArray3[np.float64]


class ExtendedNodeArray(NodeArray):
    """Extends the node array with an output value"""

    u: NDArray[np.float64]


class ExtendedNodeArrayWithDefaults(ExtendedNodeArray):
    """Extends the node array with an output value"""

    _defaults: ClassVar = {"u": 0}

    u: NDArray[np.float64]


class AlteredLineArray(LineArray):
    i_from: NDArray[np.float64]


class AlteredLineArrayWithDefaults(AlteredLineArray):
    """Extends the line array with a defaulted output value"""
    _defaults: ClassVar = {"i_from": 0}


class ReferenceIdArray(FancyArray):
    """A user defined array that does not inherit from any existing grid array with id references."""

    branch_id: NDArray[np.int32]
    node_id: NDArray[np.int32]

    _id_columns: ClassVar[set[str]] = {"branch_id", "node_id"}
    _defaults: ClassVar[dict[str, int]] = {"branch_id": 42, "node_id": 43}
