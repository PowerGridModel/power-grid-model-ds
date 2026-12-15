# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Base grid classes"""

from typing import TypeVar

from power_grid_model_ds.grid import Grid

G = TypeVar("G", bound="OldGrid")

# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-public-methods


# @dataclass
class OldGrid(Grid):
    """Grid object containing the entire network and interface to interact with it.

    Examples:

        >>> from power_grid_model_ds import OldGrid
        >>> grid = OldGrid()
        >>> grid
    """
