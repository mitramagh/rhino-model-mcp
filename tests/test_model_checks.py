"""Tests that each check finds the planted mistakes, and only those."""

import rhino3dm

from rhino_model_mcp.model_checks import (
    find_empty_layers,
    find_model_problems,
    find_objects_on_default_layer,
    find_objects_with_duplicate_names,
    find_objects_with_no_size,
    find_unnamed_objects,
)

BLACK = (0, 0, 0, 255)


def test_unnamed_objects(sample_model):
    unnamed_objects = find_unnamed_objects(sample_model)
    assert len(unnamed_objects) == 2
    assert unnamed_objects[0]["layer"] == "Building::Walls"
    assert unnamed_objects[1]["layer"] == "Building::Columns"


def test_name_with_only_spaces_counts_as_unnamed():
    model = rhino3dm.File3dm()
    model.Layers.AddLayer("Walls", BLACK)
    attributes = rhino3dm.ObjectAttributes()
    attributes.Name = "   "
    model.Objects.AddPoint(rhino3dm.Point3d(0, 0, 0), attributes)
    assert len(find_unnamed_objects(model)) == 1


def test_objects_on_default_layer(sample_model):
    objects_on_default_layer = find_objects_on_default_layer(sample_model)
    assert len(objects_on_default_layer) == 1
    assert objects_on_default_layer[0]["name"] == "Test box"


def test_empty_layers(sample_model):
    # The parent layer "Building" has no objects either, but it has sub-layers.
    assert find_empty_layers(sample_model) == ["Building::Stairs"]


def test_empty_default_layer_is_not_a_problem():
    model = rhino3dm.File3dm()
    model.Layers.AddLayer("Default", BLACK)
    assert find_empty_layers(model) == []


def test_objects_with_no_size(sample_model):
    objects_with_no_size = find_objects_with_no_size(sample_model)
    assert len(objects_with_no_size) == 1
    assert objects_with_no_size[0]["name"] == "Stray point"


def test_flat_line_still_has_a_size():
    model = rhino3dm.File3dm()
    model.Layers.AddLayer("Lines", BLACK)
    start = rhino3dm.Point3d(0, 0, 0)
    end = rhino3dm.Point3d(5, 0, 0)
    model.Objects.AddLine(start, end)
    assert find_objects_with_no_size(model) == []


def test_sample_has_no_duplicate_names(sample_model):
    # The sample has two unnamed objects. They must not count as duplicates.
    assert find_objects_with_duplicate_names(sample_model) == []


def test_duplicate_names_are_found(sample_model):
    # This changes the model in memory only, not sample.3dm.
    attributes = rhino3dm.ObjectAttributes()
    attributes.Name = "Column 1"
    sample_model.Objects.AddPoint(rhino3dm.Point3d(0, 0, 0), attributes)

    duplicates = find_objects_with_duplicate_names(sample_model)
    assert len(duplicates) == 2
    assert duplicates[0]["name"] == "Column 1"
    assert duplicates[1]["name"] == "Column 1"


def test_all_checks_are_in_the_report(sample_model):
    problems = find_model_problems(sample_model)
    assert problems["unnamed_objects"]["total_count"] == 2
    assert problems["objects_on_default_layer"]["total_count"] == 1
    assert problems["empty_layers"]["total_count"] == 1
    assert problems["objects_with_no_size"]["total_count"] == 1
    assert problems["objects_with_duplicate_names"]["total_count"] == 0


def create_model_with_unnamed_points(point_count):
    model = rhino3dm.File3dm()
    model.Layers.AddLayer("Walls", BLACK)
    for point_number in range(point_count):
        model.Objects.AddPoint(rhino3dm.Point3d(point_number, 0, 0))
    return model


def test_list_of_exactly_50_is_complete():
    problems = find_model_problems(create_model_with_unnamed_points(50))
    unnamed_objects = problems["unnamed_objects"]
    assert unnamed_objects["total_count"] == 50
    assert unnamed_objects["was_cut_off"] is False
    assert len(unnamed_objects["items"]) == 50


def test_longer_list_is_cut_off_at_50():
    model = create_model_with_unnamed_points(51)
    unnamed_objects = find_model_problems(model)["unnamed_objects"]
    assert unnamed_objects["total_count"] == 51
    assert unnamed_objects["was_cut_off"] is True
    assert unnamed_objects["items"] == find_unnamed_objects(model)[:50]


def test_empty_layers_are_cut_off_too():
    model = rhino3dm.File3dm()
    for layer_number in range(51):
        model.Layers.AddLayer(f"Layer {layer_number}", BLACK)
    empty_layers = find_model_problems(model)["empty_layers"]
    assert empty_layers["total_count"] == 51
    assert empty_layers["was_cut_off"] is True
    assert len(empty_layers["items"]) == 50
