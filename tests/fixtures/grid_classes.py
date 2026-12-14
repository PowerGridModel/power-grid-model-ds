# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0
from power_grid_model_ds import GraphContainer
from power_grid_model_ds.arrays import NodeArray, TransformerArray, LineArray, LinkArray, SymLoadArray, SourceArray
from power_grid_model_ds.grid import Grid
from tests.fixtures.arrays import ExtendedNodeArray, ExtendedLineArray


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
    """Test grid with extended arrays"""

    node: ExtendedNodeArray
    line: ExtendedLineArray

    value_extension: float = 0.0
    str_extension: str = "default"
