"""Creates examples/sample.3dm: a small building with a few deliberate mistakes.

This is the only code in the project that writes a .3dm file.
"""

from pathlib import Path

import rhino3dm

SAMPLE_PATH = Path(__file__).parent / "sample.3dm"
GREY = (128, 128, 128, 255)


def add_box(model, name, layer_index, lowest_corner, size):
    """Add a solid box. Corner and size are (x, y, z) in metres."""
    x, y, z = lowest_corner
    width, depth, height = size
    box = rhino3dm.BoundingBox(x, y, z, x + width, y + depth, z + height)

    attributes = rhino3dm.ObjectAttributes()
    attributes.Name = name
    attributes.LayerIndex = layer_index
    model.Objects.AddBrep(rhino3dm.Brep.CreateFromBox(box), attributes)


def add_layers(model):
    """Add the layers and return their index numbers by short name."""
    layer_indexes = {}
    layer_indexes["Default"] = model.Layers.AddLayer("Default", GREY)

    building_index = model.Layers.AddLayer("Building", GREY)
    building_id = model.Layers.FindIndex(building_index).Id

    # Mistake: nothing is ever placed on the Stairs layer.
    for layer_name in ["Walls", "Slabs", "Columns", "Stairs"]:
        layer_indexes[layer_name] = model.Layers.AddLayer(
            layer_name, GREY, building_id
        )
    return layer_indexes


def add_slabs(model, layer_index):
    """Add a floor and a roof, 10 x 8 metres."""
    add_box(model, "Ground slab", layer_index, (0, 0, -0.2), (10, 8, 0.2))
    add_box(model, "Roof slab", layer_index, (0, 0, 3), (10, 8, 0.2))


def add_walls(model, layer_index):
    """Add four walls, 0.2 metres thick and 3 metres high."""
    add_box(model, "South wall", layer_index, (0, 0, 0), (10, 0.2, 3))
    add_box(model, "North wall", layer_index, (0, 7.8, 0), (10, 0.2, 3))
    add_box(model, "East wall", layer_index, (9.8, 0.2, 0), (0.2, 7.6, 3))
    # Mistake: the west wall has no name.
    add_box(model, "", layer_index, (0, 0.2, 0), (0.2, 7.6, 3))


def add_columns(model, layer_index):
    """Add four columns, 0.3 x 0.3 metres and 3 metres high."""
    column_size = (0.3, 0.3, 3)
    add_box(model, "Column 1", layer_index, (3, 2.5, 0), column_size)
    add_box(model, "Column 2", layer_index, (6.7, 2.5, 0), column_size)
    add_box(model, "Column 3", layer_index, (3, 5.2, 0), column_size)
    # Mistake: the fourth column has no name.
    add_box(model, "", layer_index, (6.7, 5.2, 0), column_size)


def add_misplaced_objects(model, layer_indexes):
    """Add two more mistakes: a box on the Default layer and a point with no size."""
    add_box(model, "Test box", layer_indexes["Default"], (12, 0, 0), (1, 1, 1))

    attributes = rhino3dm.ObjectAttributes()
    attributes.Name = "Stray point"
    attributes.LayerIndex = layer_indexes["Walls"]
    model.Objects.AddPoint(rhino3dm.Point3d(5, 4, 0), attributes)


def create_sample_model():
    """Build the sample model in memory."""
    model = rhino3dm.File3dm()
    model.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Meters

    layer_indexes = add_layers(model)
    add_slabs(model, layer_indexes["Slabs"])
    add_walls(model, layer_indexes["Walls"])
    add_columns(model, layer_indexes["Columns"])
    add_misplaced_objects(model, layer_indexes)
    return model


def save_model(model, path):
    """Save the model without storing the path of your computer inside the file."""
    # model.Write would store the full path, including your user name.
    file_bytes = model.ToByteArray()
    if not file_bytes:
        raise RuntimeError(f"Could not create the file content for {path}")
    Path(path).write_bytes(file_bytes)


def main():
    save_model(create_sample_model(), SAMPLE_PATH)
    print(f"Created {SAMPLE_PATH}")


if __name__ == "__main__":
    main()
