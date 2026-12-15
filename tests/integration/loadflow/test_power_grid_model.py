# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

import pytest
from power_grid_model import PowerGridModel, TapChangingStrategy

from power_grid_model_ds import GraphContainer, convert_grid_to_pgm
from power_grid_model_ds._core.data_source.generator.grid_generators import RadialGridGenerator
from power_grid_model_ds._core.model.graphs.models.base import BaseGraphModel
from tests.fixtures.grid_classes import FullGrid


class GeneratedLoadflowGrid(FullGrid):
    @classmethod
    def empty(cls, graph_model: type[BaseGraphModel]) -> "GeneratedLoadflowGrid":
        return cls(graphs=GraphContainer.empty(graph_model))


def _calculate_power_flow(grid, **kwargs):
    model = PowerGridModel(convert_grid_to_pgm(grid))
    return model.calculate_power_flow(**kwargs)


class TestCalculatePowerFlow:
    def test_load_flow_on_random_grid(self):
        grid = RadialGridGenerator(grid_class=GeneratedLoadflowGrid, nr_nodes=5, nr_sources=1, nr_nops=0).run(
            seed=0
        )
        output = _calculate_power_flow(grid)

        assert output["node"]["u"][0] == pytest.approx(10_500, 0.1)
        assert output["node"]["u"][1] == pytest.approx(10_500, 0.1)
        assert all(output["line"]["i_from"] > 0)

    def test_simple_grid(self, simple_loadflow_grid):
        output = _calculate_power_flow(simple_loadflow_grid)

        assert output["node"]["u"][0] == pytest.approx(10_500, 0.1)
        assert output["node"]["u"][1] == pytest.approx(10_500, 0.1)
        assert all(output["line"]["i_from"] > 0)

    def test_grid_with_transformer(self, loadflow_grid_with_transformer):
        output = _calculate_power_flow(loadflow_grid_with_transformer)

        assert output["node"]["u"][0] == pytest.approx(10_500, 0.1)
        assert output["node"]["u"][1] == pytest.approx(10_500, 0.1)
        assert output["node"]["u"][2] == pytest.approx(3_000, 0.1)
        assert all(output["line"]["i_from"] > 0)

    def test_grid_with_three_winding_transformer(self, grid_with_three_winding_transformer):
        output = _calculate_power_flow(grid_with_three_winding_transformer)

        assert output["node"]["u"][0] == pytest.approx(150_000, 0.1)
        assert output["node"]["u"][1] == pytest.approx(20_000, 0.1)
        assert output["node"]["u"][2] == pytest.approx(10_000, 0.1)
        assert all(output["three_winding_transformer"]["loading"] > 0)

    def test_grid_with_link(self, grid_with_link):
        output = _calculate_power_flow(grid_with_link)

        assert output["node"]["u"][0] == pytest.approx(10_500, 0.1)
        assert output["node"]["u"][1] == pytest.approx(10_500, 0.1)
        assert all(output["link"]["i_from"] > 0)

    def test_grid_with_automatic_tap_regulator(self, grid_with_tap_regulator):
        model = PowerGridModel(convert_grid_to_pgm(grid_with_tap_regulator))

        output = model.calculate_power_flow(tap_changing_strategy=TapChangingStrategy.disabled)
        assert output["node"]["u"][1] < 390
        assert output["transformer_tap_regulator"]["tap_pos"][0] <= 0

        output = model.calculate_power_flow(tap_changing_strategy=TapChangingStrategy.any_valid_tap)
        assert output["node"]["u"][1] > 390
        assert output["node"]["u"][1] < 410
        assert output["transformer_tap_regulator"]["tap_pos"][0] > 0
