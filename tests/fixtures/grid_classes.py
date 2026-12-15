# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0
from power_grid_model_ds import GraphContainer
from power_grid_model_ds.arrays import (
    AsymCurrentSensorArray,
    AsymGenArray,
    AsymLineArray,
    AsymLoadArray,
    AsymPowerSensorArray,
    AsymVoltageSensorArray,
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
from power_grid_model_ds.grid import Grid
from tests.fixtures.arrays import ExtendedLineArray, ExtendedNodeArray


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


class ThreeWindingGrid(BasicGrid):
    """Test grid with a three winding transformer"""

    three_winding_transformer: ThreeWindingTransformerArray


class FullGrid(ThreeWindingGrid):
    """Test grid with all components including three winding transformer"""

    generic_branch: GenericBranchArray
    asym_line: AsymLineArray

    sym_gen: SymGenArray
    asym_load: AsymLoadArray
    asym_gen: AsymGenArray
    shunt: ShuntArray

    # regulators
    transformer_tap_regulator: TransformerTapRegulatorArray
    voltage_regulator: VoltageRegulatorArray

    # sensors
    sym_power_sensor: SymPowerSensorArray
    sym_voltage_sensor: SymVoltageSensorArray
    sym_current_sensor: SymCurrentSensorArray
    asym_power_sensor: AsymPowerSensorArray
    asym_voltage_sensor: AsymVoltageSensorArray
    asym_current_sensor: AsymCurrentSensorArray

    fault: FaultArray


class ExtendedGrid(BasicGrid):
    """Test grid with extended arrays"""

    node: ExtendedNodeArray
    line: ExtendedLineArray

    value_extension: float = 0.0
    str_extension: str = "default"
