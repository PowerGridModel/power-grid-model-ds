# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Internal grid schema shared by the grid and component generators."""

from power_grid_model_ds.arrays import LineArray, NodeArray, SourceArray, SymLoadArray, TransformerArray
from power_grid_model_ds.grid import Grid


class RadialGrid(Grid):
    """Working grid containing the components required for radial generation."""

    node: NodeArray
    line: LineArray
    transformer: TransformerArray

    source: SourceArray
    sym_load: SymLoadArray
