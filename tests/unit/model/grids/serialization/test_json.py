# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Comprehensive unit tests for Grid serialization with power-grid-model compatibility."""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import numpy as np
import pytest
from numpy.typing import NDArray
from power_grid_model import DatasetType
from power_grid_model.utils import json_serialize_to_file

from power_grid_model_ds import OldGrid, PowerGridModelInterface
from power_grid_model_ds._core.model.arrays.base.array import FancyArray
from power_grid_model_ds._core.model.containers.helpers import container_equal
from power_grid_model_ds._core.utils.misc import array_equal_with_nan
from power_grid_model_ds.arrays import LineArray, NodeArray as BaseNodeArray


class ExtendedNodeArray(BaseNodeArray):
    """Test array with extended columns"""

    _defaults: ClassVar = {"u": 0.0, "analysis_flag": 0}
    u: NDArray[np.float64]
    analysis_flag: NDArray[np.int32]


class ExtendedLineArray(LineArray):
    """Test array with extended columns"""

    _defaults: ClassVar = {"i_from": 0.0, "loading_factor": 0.0}
    i_from: NDArray[np.float64]
    loading_factor: NDArray[np.float64]


@dataclass
class ExtendedGrid(OldGrid):
    """Test grid with extended arrays"""

    node: ExtendedNodeArray
    line: ExtendedLineArray

    value_extension: float = 0.0
    str_extension: str = "default"


class CustomClass:
    """A non-serializable extension class"""

    def __init__(self):
        self.data = "my data"


@dataclass
class GridWithCustomClass(OldGrid):
    """Grid with a custom class attribute (by default not serializable)"""

    custom_class: CustomClass = field(default_factory=CustomClass)


class CustomClassEncoder(json.JSONEncoder):
    """Custom class encoder"""

    def default(self, obj):
        if isinstance(obj, CustomClass):
            return obj.data
        return super().default(obj)


@pytest.fixture
def basic_grid():
    """Basic grid fixture"""
    return OldGrid.from_txt("1 2", "2 3", "S10 1")


@pytest.fixture
def extended_grid():
    """Extended grid fixture with additional columns"""
    grid = ExtendedGrid.empty()
    grid.value_extension = 1.0
    grid.str_extension = "not_default"
    nodes = ExtendedNodeArray(
        id=[1, 2, 3], u_rated=[10500, 10500, 10500], u=[10450, 10400, 10350], analysis_flag=[1, 0, 1]
    )
    lines = ExtendedLineArray(
        id=[10, 11],
        from_node=[1, 2],
        to_node=[2, 3],
        from_status=[1, 1],
        to_status=[1, 1],
        r1=[0.1, 0.15],
        x1=[0.2, 0.25],
        c1=[1e-6, 1.2e-6],
        tan1=[0.0, 0.0],
        i_n=[400, 350],
        i_from=[150.5, 120.3],
        loading_factor=[0.75, 0.68],
    )
    grid.append(nodes)
    grid.append(lines)
    return grid


class TestSerializationRoundtrips:
    """Test serialization across different formats and configurations"""

    @pytest.mark.parametrize("grid_fixture", ["basic_grid", "grid"])
    def test_serialization_roundtrip(self, request, grid_fixture: str, tmp_path: Path):
        """Test serialization roundtrip

        Scenarios:
        - Basic grid
        - Extended grid with extended arrays and additional non-array attributes
        - Empty grid
        """
        path = tmp_path / "grid.json"
        grid: OldGrid = request.getfixturevalue(grid_fixture)

        grid.serialize(path)
        loaded_grid = OldGrid.deserialize(path)
        assert loaded_grid == grid

    @pytest.mark.parametrize("grid_fixture", ["basic_grid", "grid"])
    def test_pgm_roundtrip(self, request, grid_fixture: str, tmp_path: Path):
        """Test roundtrip serialization for PGM-compatible grid"""
        # Grid
        grid: OldGrid = request.getfixturevalue(grid_fixture)

        # Replace nan values with dummy value. Otherwise PGM's json_serialize_to_file will remove these columns.
        grid.node.u_rated = 42

        grid.line.r1 = 42
        grid.line.x1 = 42
        grid.line.c1 = 42
        grid.line.tan1 = 42
        grid.line.i_n = 42

        input_data = PowerGridModelInterface(grid).create_input_from_grid()

        path = tmp_path / "input.json"
        json_serialize_to_file(path, input_data, dataset_type=DatasetType.input)

        loaded_grid = OldGrid.deserialize(path)

        loaded_input_data = PowerGridModelInterface(loaded_grid).create_input_from_grid()

        for array_name in input_data:
            original_array = input_data[array_name]
            loaded_array = loaded_input_data[array_name]

            assert array_equal_with_nan(original_array, loaded_array), f"Array '{array_name}' does not match"

    def test_nan_serializes_as_json_null(self, basic_grid: OldGrid, tmp_path: Path):
        basic_grid.node.u_rated[0] = np.nan

        path = basic_grid.serialize(tmp_path / "grid.json")
        with path.open(encoding="utf-8") as file:
            file_data = json.load(file)

        string_data = json.loads(basic_grid.serialize(mode="json_string"))

        assert file_data["data"]["node"][0]["u_rated"] is None
        assert string_data["data"]["node"][0]["u_rated"] is None

    def test_deserialize_legacy_nan_json(self):
        path = Path(__file__).parent / "data" / "legacy_nan.json"

        grid = OldGrid.deserialize(path)

        assert np.isnan(grid.node.u_rated[0])


class TestSerializationMetadata:
    """Test serialization metadata and backward-compatible loading."""

    def test_serializes_grid_metadata(self, basic_grid: OldGrid, tmp_path: Path):
        path = basic_grid.serialize(tmp_path / "grid.json")
        with path.open(encoding="utf-8") as file:
            file_data = json.load(file)

        string_data = json.loads(basic_grid.serialize(mode="json_string"))

        expected_metadata = {"version": "1.0", "type": "grid"}
        assert set(file_data) == {"version", "type", "data"}
        assert set(string_data) == {"version", "type", "data"}
        assert {key: file_data[key] for key in expected_metadata} == expected_metadata
        assert {key: string_data[key] for key in expected_metadata} == expected_metadata

    @pytest.mark.parametrize("serialization_type", ["grid", DatasetType.input.value])
    def test_deserializes_supported_metadata_types(self, serialization_type: str):
        data = {
            "version": "1.0",
            "type": serialization_type,
            "data": {"node": [{"id": 1, "u_rated": 10000}]},
        }

        grid = OldGrid.from_json_string(json.dumps(data))

        assert grid.node.id.tolist() == [1]

    @pytest.mark.parametrize("version", ["2.0", None])
    def test_rejects_unsupported_version(self, version: str | None):
        data: dict[str, object] = {"version": version, "type": "grid", "data": {}}

        with pytest.raises(ValueError, match="Unsupported serialization version"):
            OldGrid.from_json_string(json.dumps(data))

    @pytest.mark.parametrize("serialization_type", ["output", None])
    def test_rejects_unsupported_type(self, serialization_type: str | None):
        data: dict[str, object] = {"version": "1.0", "type": serialization_type, "data": {}}

        with pytest.raises(ValueError, match="Unsupported serialization type"):
            OldGrid.from_json_string(json.dumps(data))


class TestCrossTypeCompatibility:
    """Test cross-type loading and compatibility"""

    def test_basic_to_extended_loading(self, basic_grid: OldGrid, tmp_path: Path):
        """Test loading basic grid into extended type"""
        path = tmp_path / "basic.json"

        # Save basic grid
        basic_grid.serialize(path)
        loaded_grid = ExtendedGrid.deserialize(path)

        # Core data should transfer
        assert container_equal(basic_grid, loaded_grid, ignore_extras=True, fields_to_ignore=["graphs"])

    def test_extended_to_basic_loading(self, extended_grid: ExtendedGrid, tmp_path: Path):
        """Test loading extended grid into basic type"""
        path = tmp_path / "extended.json"

        # Save extended grid
        extended_grid.serialize(path)
        loaded_grid = OldGrid.deserialize(path)

        # Core data should transfer
        assert container_equal(loaded_grid, extended_grid, ignore_extras=True, fields_to_ignore=["graphs"])


class TestExtensionHandling:
    """Test extension data handling and edge cases"""

    def test_custom_array_serialization_roundtrip(self, tmp_path: Path):
        """Test serialization and loading of grids with custom arrays"""

        # Create a custom array type that properly extends FancyArray
        class CustomMetadataArray(FancyArray):
            """Custom metadata array for testing"""

            _defaults: ClassVar = {"metadata_value": 0.0, "category": 0}

            id: NDArray[np.int32]
            metadata_value: NDArray[np.float64]
            category: NDArray[np.int32]

        # Create a grid with custom arrays
        @dataclass
        class GridWithCustomArray(OldGrid):
            custom_metadata: CustomMetadataArray

        # Create test grid with custom data
        grid = GridWithCustomArray.empty()

        # Add some basic grid data
        nodes = grid.node.__class__(id=[1, 2], u_rated=[10000, 10000])
        grid.append(nodes)

        # Add custom metadata
        custom_data = CustomMetadataArray(id=[100, 200, 300], metadata_value=[1.5, 2.5, 3.5], category=[1, 2, 1])
        grid.custom_metadata = custom_data

        # Test JSON serialization
        json_path = tmp_path / "custom_array.json"
        grid.serialize(json_path)

        # Load back and verify
        loaded_grid = GridWithCustomArray.deserialize(json_path)

        # Verify core data
        assert loaded_grid.node.size == 2
        np.testing.assert_array_equal(loaded_grid.node.id, [1, 2])

        # Verify custom array was preserved
        assert hasattr(loaded_grid, "custom_metadata")
        assert loaded_grid.custom_metadata.size == 3
        np.testing.assert_array_equal(loaded_grid.custom_metadata.id, [100, 200, 300])
        np.testing.assert_array_almost_equal(loaded_grid.custom_metadata.metadata_value, [1.5, 2.5, 3.5])
        np.testing.assert_array_equal(loaded_grid.custom_metadata.category, [1, 2, 1])

    def test_non_serializable_extension(self, tmp_path: Path):
        path = tmp_path / "non_serializable.json"

        grid = GridWithCustomClass.empty()
        assert grid.custom_class.data == "my data"

        with pytest.raises(TypeError):
            grid.serialize(path)

    def test_custom_json_encoder(self, tmp_path: Path):
        path = tmp_path / "custom_json_encoder.json"
        grid = GridWithCustomClass.empty()

        assert not path.is_file()
        grid.serialize(path, cls=CustomClassEncoder)
        assert path.is_file()


class TestDeserialize:
    def test_deserialize_without_metadata(self, tmp_path: Path):
        """Legacy JSON without version or type metadata remains supported."""
        path = tmp_path / "json_data.json"

        data = {"node": [{"id": 1, "u_rated": 10000}, {"id": 2, "u_rated": 20000}]}

        with Path(path).open("w", encoding="utf-8") as f:
            json.dump({"data": data}, f)

        grid = OldGrid.deserialize(path)
        assert grid.node.size == 2

        assert grid.node.id.tolist() == [1, 2]
        assert grid.node.u_rated.tolist() == [10000, 20000]

    def test_extended_grid(self, tmp_path: Path):
        extended_data = {
            "node": [
                {"id": 1, "u_rated": 10000, "analysis_flag": 42},
                {"id": 2, "u_rated": 10000, "analysis_flag": 43},
            ],
            "value_extension": 4.2,
        }

        path = tmp_path / "json_data.json"
        with Path(path).open("w", encoding="utf-8") as f:
            json.dump({"data": extended_data}, f)

        grid = ExtendedGrid.deserialize(path)
        assert grid.value_extension == 4.2
        assert grid.node.analysis_flag.tolist() == [42, 43]

    def test_unexpected_field(self, tmp_path: Path):
        path = tmp_path / "incompatible.json"

        # Create incompatible JSON data
        incompatible_data = {
            "node": [{"id": 1, "u_rated": 10000}, {"id": 2, "u_rated": 10000}],
            "unexpected_field": "unexpected_value",
        }

        # Write incompatible data to file
        with Path(path).open("w", encoding="utf-8") as f:
            json.dump({"data": incompatible_data}, f)

        grid = OldGrid.deserialize(path)
        assert not hasattr(grid, "unexpected_field")

    def test_missing_defaulted_array_field(self, tmp_path: Path):
        path = tmp_path / "missing_array.json"

        # Node data does not contain 'id' field, but there is a default
        missing_array_data = {
            "node": [{"u_rated": 10000}, {"u_rated": 10000}],
        }

        # Write data to file
        with Path(path).open("w", encoding="utf-8") as f:
            json.dump({"data": missing_array_data}, f)

        OldGrid.deserialize(path)

    def test_missing_required_array_field(self, tmp_path: Path):
        path = tmp_path / "missing_array.json"

        # Node data does not contain 'id' field, but there is a default
        missing_array_data = {
            "node": [{"id": 10000}, {"id": 123}],
        }

        # Write data to file
        with Path(path).open("w", encoding="utf-8") as f:
            json.dump({"data": missing_array_data}, f)

        with pytest.raises(ValueError, match=re.escape("Missing required columns: {'u_rated'}")):
            OldGrid.deserialize(path)

    def test_some_records_miss_data(self, tmp_path):
        path = tmp_path / "incomplete_array.json"
        incomplete_data = {
            "node": [{"id": 1, "u_rated": 10000}, {"u_rated": 10000}, {"id": 3}],
        }

        with Path(path).open("w", encoding="utf-8") as f:
            json.dump({"data": incomplete_data}, f)

        with pytest.raises(
            ValueError,
            match=r"Some records in column '(id|u_rated)' have missing values. "
            "For defaulted columns, either provide all values or none.",
        ):
            OldGrid.deserialize(path)


class TestJsonStringRoundtrips:
    """Test serialize/deserialize with mode="json_string"."""

    def test_basic_grid_json_string_roundtrip(self, basic_grid: OldGrid):
        s = basic_grid.serialize(mode="json_string")
        assert isinstance(s, str)
        restored = OldGrid.from_json_string(s)
        assert restored == basic_grid

    def test_extended_grid_json_string_roundtrip(self, extended_grid: ExtendedGrid):
        s = extended_grid.serialize(mode="json_string")
        restored = ExtendedGrid.from_json_string(s)
        assert restored == extended_grid

    def test_json_string_matches_json_file(self, basic_grid: OldGrid, tmp_path: Path):
        s = basic_grid.serialize(mode="json_string")
        path = basic_grid.serialize(tmp_path / "grid.json")
        with path.open() as f:
            assert json.loads(s) == json.load(f)

    def test_json_string_kwargs_forwarded(self, basic_grid: OldGrid):
        s = basic_grid.serialize(mode="json_string", indent=2)
        assert "\n" in s

    def test_cross_type_json_string_loading(self, basic_grid: OldGrid):
        s = basic_grid.serialize(mode="json_string")
        restored = ExtendedGrid.from_json_string(s)
        assert isinstance(restored, ExtendedGrid)

    def test_serialize_invalid_mode(self, basic_grid: OldGrid):
        with pytest.raises(ValueError, match="Invalid mode"):
            basic_grid.serialize(mode="xml")  # type: ignore[call-overload]
