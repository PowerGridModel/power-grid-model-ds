# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Base grid classes"""

from dataclasses import dataclass, fields
from pathlib import Path
from typing import Literal, Self, TypeVar, overload

import numpy as np
import numpy.typing as npt

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.graphs.container import GraphContainer
from power_grid_model_ds._core.model.graphs.models import RustworkxGraphModel
from power_grid_model_ds._core.model.graphs.models.base import BaseGraphModel
from power_grid_model_ds._core.model.grids._feeders import set_feeder_ids
from power_grid_model_ds._core.model.grids._helpers import (
    create_empty_grid,
    create_grid_from_extended_grid,
    merge_grids,
)
from power_grid_model_ds._core.model.grids.modify import (
    add_array_to_grid,
    delete_branch,
    delete_branch3,
    delete_node,
    make_active,
    make_inactive,
)
from power_grid_model_ds._core.model.grids._reverse import (
    get_reversed_branches,
    reverse_branches,
    set_branch_orientations,
)
from power_grid_model_ds._core.model.grids._search import (
    find_differences_between_grids,
    get_branch_arrays,
    get_branches,
    get_downstream_nodes,
    get_nearest_substation_node,
    get_typed_branches,
)
from power_grid_model_ds.grid import Grid
from power_grid_model_ds._core.model.grids.serialization.json import (
    deserialize_from_json,
    deserialize_from_json_string,
    serialize_to_json,
    serialize_to_json_string,
)
from power_grid_model_ds._core.model.grids.serialization.string import (
    deserialize_from_str,
    deserialize_from_txt_file,
    serialize_to_str,
)
from power_grid_model_ds.arrays import (
    AsymCurrentSensorArray,
    AsymGenArray,
    AsymLineArray,
    AsymLoadArray,
    AsymPowerSensorArray,
    AsymVoltageSensorArray,
    Branch3Array,
    BranchArray,
    FaultArray,
    GenericBranchArray,
    LineArray,
    LinkArray,
    NodeArray,
    ShuntArray,
    SourceArray,
    SymCurrentSensorArray,
    SymGenArray,
    SymLoadArray,
    SymPowerSensorArray,
    SymVoltageSensorArray,
    ThreeWindingTransformerArray,
    TransformerArray,
    TransformerTapRegulatorArray,
    VoltageRegulatorArray,
)

G = TypeVar("G", bound="OldGrid")

# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-public-methods


# @dataclass
class OldGrid(Grid):
    """Grid object containing the entire network and interface to interact with it.

    Examples:

        >>> from power_grid_model_ds import OldGrid
        >>> grid = OldGrid.empty()
        >>> grid
    """
