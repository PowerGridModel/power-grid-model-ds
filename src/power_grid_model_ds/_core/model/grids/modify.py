# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

import logging
from typing import TYPE_CHECKING

import numpy as np

from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds.arrays import (
    ApplianceArray,
    Branch3Array,
    BranchArray,
    NodeArray,
)
from power_grid_model_ds.manage_ids import rebuild_ids

if TYPE_CHECKING:
    from power_grid_model_ds.grid import Grid

    from .base import OldGrid


_logger = logging.getLogger(__name__)


def add_array_to_grid(grid: "OldGrid", array: FancyArray, check_max_id: bool = True) -> None:
    """See grid.add()"""
    grid._append(array, check_max_id=check_max_id)  # noqa # pylint: disable=protected-access
    # pylint: disable=protected-access
    grid.graphs._append(array)  # noqa: SLF001, pylint: disable=protected-access


def make_active(grid: "OldGrid", branch: BranchArray) -> None:
    """See Grid.make_active()"""
    array_field = grid.find_array_field(branch.__class__)
    array_attr = getattr(grid, array_field.name)
    branch_mask = array_attr.id == branch.id
    already_active = bool(array_attr[branch_mask].is_active)
    array_attr.from_status[branch_mask] = 1
    array_attr.to_status[branch_mask] = 1
    setattr(grid, array_field.name, array_attr)

    if not already_active:
        grid.graphs.make_active(branch=branch)
    else:
        _logger.warning("Branch %s is already active", branch.id.tolist())
    _logger.debug("activated branch %s", branch.id.tolist())


def make_inactive(grid, branch: BranchArray, at_to_side: bool = True) -> None:
    """See Grid.make_inactive()"""
    array_field = grid.find_array_field(branch.__class__)
    array_attr = getattr(grid, array_field.name)
    branch_mask = array_attr.id == branch.id
    already_inactive = bool(~array_attr[branch_mask].is_active)
    status_side = "to_status" if at_to_side else "from_status"
    array_attr[status_side][branch_mask] = 0
    setattr(grid, array_field.name, array_attr)

    if not already_inactive:
        grid.graphs.make_inactive(branch=branch)
    else:
        _logger.warning("Branch %s is already inactive", branch.id.tolist())
    _logger.debug("deactivated branch %s", branch.id.tolist())


def delete_node(grid: "OldGrid", node: NodeArray) -> None:
    """See Grid.delete_node()"""
    grid.node = grid.node.exclude(id=node.id)

    ids_to_exclude = np.concatenate(
        [
            grid.sym_load.filter(node=node.id).id,
            grid.sym_gen.filter(node=node.id).id,
            grid.asym_load.filter(node=node.id).id,
            grid.asym_gen.filter(node=node.id).id,
            grid.source.filter(node=node.id).id,
            grid.shunt.filter(node=node.id).id,
            node.id,
        ]
    )
    grid.sym_power_sensor = grid.sym_power_sensor.exclude(measured_object=ids_to_exclude)
    grid.asym_power_sensor = grid.asym_power_sensor.exclude(measured_object=ids_to_exclude)
    grid.voltage_regulator = grid.voltage_regulator.exclude(regulated_object=ids_to_exclude)

    grid.sym_voltage_sensor = grid.sym_voltage_sensor.exclude(measured_object=node.id)
    grid.asym_voltage_sensor = grid.asym_voltage_sensor.exclude(measured_object=node.id)

    grid.sym_load = grid.sym_load.exclude(node=node.id)
    grid.sym_gen = grid.sym_gen.exclude(node=node.id)
    grid.asym_load = grid.asym_load.exclude(node=node.id)
    grid.asym_gen = grid.asym_gen.exclude(node=node.id)
    grid.source = grid.source.exclude(node=node.id)
    grid.shunt = grid.shunt.exclude(node=node.id)

    grid.fault = grid.fault.exclude(fault_object=node.id)

    for branch_array in grid.branch_arrays:
        matching_branches = branch_array.filter(from_node=node.id, to_node=node.id, mode_="OR")
        grid.delete_branch(matching_branches)

    matching_three_winding_transformers = grid.three_winding_transformer.filter(
        node_1=node.id, node_2=node.id, node_3=node.id, mode_="OR"
    )
    grid.delete_branch3(matching_three_winding_transformers)

    grid.graphs.delete_node(node=node)
    rebuild_ids(grid)
    _logger.debug("deleted node %s", node.id.tolist())


def delete_branch(grid: "OldGrid", branch: BranchArray) -> None:
    """See Grid.delete_branch()"""
    _delete_branch_array(branch=branch, grid=grid)
    grid.graphs.delete_branch(branch=branch)
    rebuild_ids(grid)
    _logger.debug(
        "deleted branch %s from %s to %s", branch.id.tolist(), branch.from_node.tolist(), branch.to_node.tolist()
    )


def delete_branch3(grid: "OldGrid", branch: Branch3Array) -> None:
    """See Grid.delete_branch3()"""
    _delete_branch_array(branch=branch, grid=grid)
    grid.graphs.delete_branch3(branch=branch)
    rebuild_ids(grid)
    _logger.debug("deleted branch3 %s", branch.id.tolist())


def _delete_branch_array(branch: BranchArray | Branch3Array, grid: "OldGrid"):
    # Delete a branch or branch3 array from the grid.
    array_field = grid.find_array_field(branch.__class__)
    array_attr = getattr(grid, array_field.name)
    setattr(grid, array_field.name, array_attr.exclude(id=branch.id))

    grid.sym_power_sensor = grid.sym_power_sensor.exclude(measured_object=branch.id)
    grid.asym_power_sensor = grid.asym_power_sensor.exclude(measured_object=branch.id)
    grid.sym_current_sensor = grid.sym_current_sensor.exclude(measured_object=branch.id)
    grid.asym_current_sensor = grid.asym_current_sensor.exclude(measured_object=branch.id)
    grid.transformer_tap_regulator = grid.transformer_tap_regulator.exclude(regulated_object=branch.id)


def delete_appliance(grid: "OldGrid", appliance: ApplianceArray) -> None:
    """See Grid.delete_appliance()"""
    # Delete a branch or branch3 array from the grid.
    array_field = grid.find_array_field(appliance.__class__)
    array_attr = getattr(grid, array_field.name)
    setattr(grid, array_field.name, array_attr.exclude(id=appliance.id))

    grid.sym_power_sensor = grid.sym_power_sensor.exclude(measured_object=appliance.id)
    grid.asym_power_sensor = grid.asym_power_sensor.exclude(measured_object=appliance.id)
    grid.voltage_regulator = grid.voltage_regulator.exclude(regulated_object=appliance.id)
    rebuild_ids(grid)
    _logger.debug("deleted appliance %s", appliance.id.tolist())


def resolve_array_input(
    grid: "Grid", args: tuple[FancyArray, ...], named_arrays: dict[str, FancyArray]
) -> tuple[str, FancyArray]:
    """Resolve the input array, either passed positionally or by field name,
    ensuring it matches a declared array type."""
    if args and named_arrays:
        raise TypeError("Pass an array positionally or name its field, not both")
    if len(args) + len(named_arrays) != 1:
        raise TypeError("Pass exactly one array, either positionally or by field name")

    array_types = grid._array_types  # noqa: SLF001, pylint: disable=protected-access

    if args:
        array = args[0]
        if not isinstance(array, FancyArray):
            raise TypeError(f"Expected a FancyArray, got {type(array).__name__}")

        matching_fields = [name for name, array_type in array_types.items() if isinstance(array, array_type)]
        if not matching_fields:
            raise TypeError(f"No declared array field accepts {type(array).__name__}")
        if len(matching_fields) > 1:
            fields = ", ".join(sorted(matching_fields))
            raise TypeError(f"Array type {type(array).__name__} matches multiple fields: {fields}; name the field")
        name = matching_fields[0]
    else:
        name, array = next(iter(named_arrays.items()))
        array_type = array_types.get(name)
        if array_type is None:
            raise TypeError(f"Unknown array field '{name}' for {grid.__class__.__name__}")
        if not isinstance(array, array_type):
            raise TypeError(f"Expected {name} to be {array_type.__name__}, got {type(array).__name__}")

    return name, array
