# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0
import re
from copy import deepcopy

import pytest

from power_grid_model_ds import OldGrid
from power_grid_model_ds.arrays import SourceArray
from tests.fixtures.arrays import ExtendedNodeArrayWithDefaults
from tests.fixtures.grid_classes import ExtendedGrid, ReferenceIdArray


@pytest.fixture
def grid1() -> OldGrid:
    """Build a basic grid to test merging"""
    return OldGrid.from_txt("S1 2", "S1 3 link", "3 14 transformer")


@pytest.fixture
def grid2() -> OldGrid:
    """Build a basic grid to merge into the first grid"""
    return OldGrid.from_txt("S1 2", "S1 13 link", "13 14 transformer")


class TestMergeGrids:
    def test_merge_grid(self):
        grid1 = OldGrid.from_txt("S1 2", "S1 3 link", "3 4 transformer")
        grid2 = OldGrid.from_txt("S11 12", "S11 13 link", "13 14 transformer")

        offset = grid1.merge(grid2, mode="keep_ids")

        assert offset is None

        assert grid1.node.id.tolist() == [1, 2, 3, 4, 11, 12, 13, 14], (
            "Merged node ids should be equal to those of grid1 and grid2 combined"
        )

    def test_merge_grid_with_some_identical_node_ids(self, grid2: OldGrid):
        grid1 = OldGrid.from_txt("S1 2", "S1 3 link", "3 4 transformer")
        source = SourceArray(id=[501], node=[1], status=[1], u_ref=[0.0])
        grid1.append(source)
        grid2.append(source)

        offset = grid1.merge(grid2, mode="recalculate_ids")
        assert offset == 501
        grid1.check_ids()

        # The node ids of the second grid should be offset by 501:
        assert grid1.node.id.tolist() == [1, 2, 3, 4, 502, 503, 514, 515]

        # Verify the lines, links and transformers in the resulting grid:
        columns_to_check = ["id", "from_node", "to_node"]
        assert grid1.line.data[columns_to_check].tolist() == [(5, 1, 2), (516, 502, 503)]
        assert grid1.link.data[columns_to_check].tolist() == [(6, 1, 3), (517, 502, 514)]
        assert grid1.transformer.data[columns_to_check].tolist() == [(7, 3, 4), (518, 514, 515)]

        # Verify nodes in grid.source:
        assert grid1.source.node.tolist() == [1, 502]

    def test_merge_grid_with_some_identical_lines(self, grid1: OldGrid, grid2: OldGrid):
        # Now both grids have 14 as highest node id, so both will have branch ids 15, 16 and 17:
        offset = grid1.merge(grid2, mode="recalculate_ids")
        assert offset == 17
        grid1.check_ids()

    def test_merge_grid_with_some_identical_lines_failing(self, grid1: OldGrid, grid2: OldGrid):
        with pytest.raises(
            ValueError,
            match=re.escape("Asset ids are not unique after merging! Use mode='recalculate_ids' to avoid this."),
        ):
            grid1.merge(grid2, mode="keep_ids")

    def test_merge_grid_into_a_grid_of_a_different_class(self, grid1: OldGrid):
        extended_grid = ExtendedGrid.from_txt("S1 2", "S1 13 link", "13 14 transformer")

        # Test that merging into a grid another grid with more arrays throws a type error
        # since we cannot append those arrays to anything:
        with pytest.raises(TypeError):
            grid1.merge(extended_grid, mode="recalculate_ids")

        # The other way around: test that merging into a grid another grid that lacks some arrays throws a type error
        # since those arrays will not be appended with anything:
        with pytest.raises(TypeError):
            extended_grid.merge(grid1, mode="recalculate_ids")  # type: ignore[arg-type]

    def test_merging_with_incorrect_mode(self, grid1: OldGrid, grid2: OldGrid):
        with pytest.raises(NotImplementedError):
            grid1.merge(grid2, mode="invalid_mode")  # type: ignore[call-overload]

    def test_merge_recalculate_extended_grid(self):
        grid1 = ExtendedGrid.empty()

        grid1.append(ExtendedNodeArrayWithDefaults.empty(3))  # added to create offset

        grid1.append(ReferenceIdArray.empty(3))
        grid1.user_defined.branch_id = 10
        grid1.user_defined.node_id = 20
        grid2 = deepcopy(grid1)

        offset = grid1.merge(grid2, mode="recalculate_ids")
        assert grid1.user_defined.size == 6

        assert offset == 3
        assert grid1.user_defined.branch_id.tolist() == [10, 10, 10, 10 + offset, 10 + offset, 10 + offset]
        assert grid1.user_defined.node_id.tolist() == [20, 20, 20, 20 + offset, 20 + offset, 20 + offset]
