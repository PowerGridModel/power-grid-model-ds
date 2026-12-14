# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

from dataclasses import dataclass
from typing import ClassVar

import numpy as np
from numpy._typing import NDArray

from power_grid_model_ds import FancyArray, GraphContainer
from power_grid_model_ds._core.model.grids.base import OldGrid
from power_grid_model_ds.arrays import NodeArray, TransformerArray, LineArray, LinkArray, SymLoadArray, SourceArray
from power_grid_model_ds.grid import Grid
from tests.fixtures.arrays import AlteredLineArray, ExtendedNodeArray, AlteredLineArrayWithDefaults, ExtendedNodeArrayWithDefaults, \
    ReferenceIdArray


class BasicGrid(Grid):
    graphs: GraphContainer
    """The graph representations of the grid."""

    # nodes
    node: NodeArray

    # branches
    transformer: TransformerArray
    line: LineArray
    link: LinkArray

    source: SourceArray
    sym_load: SymLoadArray


class ExtendedGrid(BasicGrid):
    """ExtendedGrid class for testing purposes."""

    node: ExtendedNodeArrayWithDefaults
    line: AlteredLineArrayWithDefaults
    user_defined: ReferenceIdArray
    extra_value: int = 123


class ExtendedGridNoDefaults(BasicGrid):
    node: ExtendedNodeArray
    line: AlteredLineArray
