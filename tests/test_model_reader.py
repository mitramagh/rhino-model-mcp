"""Tests for reading facts from a model."""

import pytest
import rhino3dm

from rhino_model_mcp.errors import ModelFileError
from rhino_model_mcp.model_checks import find_model_problems
from rhino_model_mcp.model_reader import (
    get_model_summary,
    list_layers,
    list_objects,
    open_model,
)


def test_file_with_wrong_content_is_reported(tmp_path):
    fake_path = tmp_path / "fake.3dm"
    fake_path.write_text("this is not a Rhino model")
    with pytest.raises(ModelFileError, match="damaged"):
        open_model(fake_path)


def test_file_cut_in_half_is_reported(tmp_path, sample_path):
    all_bytes = sample_path.read_bytes()
    half_length = len(all_bytes) // 2
    damaged_path = tmp_path / "damaged.3dm"
    damaged_path.write_bytes(all_bytes[:half_length])
    with pytest.raises(ModelFileError, match="damaged"):
        open_model(damaged_path)


def test_summary(sample_model):
    summary = get_model_summary(sample_model)
    assert summary["units"] == "Meters"
    assert summary["object_count"] == 12
    assert len(summary["layers"]) == 6


def test_list_layers(sample_model):
    assert list_layers(sample_model) == [
        {"name": "Default", "object_count": 1},
        {"name": "Building", "object_count": 0},
        {"name": "Building::Walls", "object_count": 5},
        {"name": "Building::Slabs", "object_count": 2},
        {"name": "Building::Columns", "object_count": 4},
        {"name": "Building::Stairs", "object_count": 0},
    ]


def test_list_objects_returns_everything_by_default(sample_model):
    result = list_objects(sample_model)
    assert result["matching_count"] == 12
    assert len(result["objects"]) == 12


def test_object_facts(sample_model):
    result = list_objects(sample_model, layer_name="Building::Slabs")
    ground_slab = result["objects"][0]
    assert ground_slab["id"] != ""
    assert ground_slab["name"] == "Ground slab"
    assert ground_slab["layer"] == "Building::Slabs"
    assert ground_slab["type"] == "Brep"
    assert ground_slab["width"] == 10
    assert ground_slab["depth"] == 8
    assert ground_slab["height"] == 0.2


def test_layer_filter(sample_model):
    result = list_objects(sample_model, layer_name="Building::Columns")
    assert result["matching_count"] == 4
    for column in result["objects"]:
        assert column["layer"] == "Building::Columns"


def test_limit_shortens_list_but_not_count(sample_model):
    result = list_objects(sample_model, limit=3)
    assert len(result["objects"]) == 3
    assert result["matching_count"] == 12


def test_limit_below_one_is_rejected(sample_model):
    with pytest.raises(ModelFileError, match="limit"):
        list_objects(sample_model, limit=0)


def test_unknown_layer_error_lists_real_layers(sample_model):
    with pytest.raises(ModelFileError, match="Unknown layer") as error:
        list_objects(sample_model, layer_name="Roof")
    assert "Building::Walls" in str(error.value)


def test_reading_does_not_change_the_file(sample_path):
    bytes_before = sample_path.read_bytes()
    model = open_model(sample_path)
    get_model_summary(model)
    list_objects(model)
    find_model_problems(model)
    assert sample_path.read_bytes() == bytes_before


def test_placed_block_is_listed_once_without_size(tmp_path):
    # Build a file with one block definition (a box) that is placed once.
    model = rhino3dm.File3dm()
    model.Layers.AddLayer("Doors", (0, 0, 0, 255))
    attributes = rhino3dm.ObjectAttributes()
    attributes.Name = "Door"
    box = rhino3dm.Brep.CreateFromBox(rhino3dm.BoundingBox(0, 0, 0, 1, 1, 2))
    origin = rhino3dm.Point3d(0, 0, 0)
    model.InstanceDefinitions.Add("Door block", "", origin, [box], [attributes])
    definition_id = model.InstanceDefinitions.FindIndex(0).Id
    move = rhino3dm.Transform.Translation(5, 0, 0)
    placed_block = rhino3dm.InstanceReferenceGeometry(definition_id, move)
    model.Objects.Add(placed_block, attributes)
    block_path = tmp_path / "block.3dm"
    assert model.Write(str(block_path), 0)

    saved_model = open_model(block_path)
    result = list_objects(saved_model)
    assert result["matching_count"] == 1
    assert result["objects"][0]["type"] == "InstanceReference"
    assert result["objects"][0]["width"] is None
    # An unknown size must not be reported as "no size".
    problems = find_model_problems(saved_model)
    assert problems["objects_with_no_size"]["total_count"] == 0
