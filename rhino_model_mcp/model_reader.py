"""Reads facts from a Rhino model. Nothing in this file writes to disk."""

import rhino3dm

from rhino_model_mcp.errors import ModelFileError

DEFAULT_OBJECT_LIMIT = 50
SIZE_DECIMALS = 6


def open_model(model_path):
    """Open a .3dm file and return the rhino3dm model."""
    try:
        model = rhino3dm.File3dm.Read(str(model_path))
    except FileNotFoundError:
        raise ModelFileError(f"Cannot open '{model_path.name}'.")

    # rhino3dm returns None, not an error, when the content is not readable.
    if model is None:
        raise ModelFileError(
            f"Cannot read '{model_path.name}': the file is damaged "
            "or is not a real Rhino file."
        )
    return model


def get_placed_objects(model):
    """Return the objects in the model, without the shapes stored inside block definitions."""
    placed_objects = []
    for model_object in model.Objects:
        if not model_object.Attributes.IsInstanceDefinitionObject:
            placed_objects.append(model_object)
    return placed_objects


def get_layer_name(model, model_object):
    """Return the full layer name of an object, such as 'Building::Walls'."""
    layer = model.Layers.FindIndex(model_object.Attributes.LayerIndex)
    if layer is None:
        return "(missing layer)"
    return layer.FullPath


def is_block(model_object):
    """Return True if the object is a placed block."""
    object_type = model_object.Geometry.ObjectType
    return object_type == rhino3dm.ObjectType.InstanceReference


def get_object_size(model_object):
    """Return width (X), depth (Y) and height (Z), or None for each if there is no size."""
    # True asks for the exact box, not a quick estimate.
    bounding_box = model_object.Geometry.GetBoundingBox(True)
    if not bounding_box.IsValid:
        return {"width": None, "depth": None, "height": None}

    diagonal = bounding_box.Diagonal
    return {
        "width": round(diagonal.X, SIZE_DECIMALS),
        "depth": round(diagonal.Y, SIZE_DECIMALS),
        "height": round(diagonal.Z, SIZE_DECIMALS),
    }


def describe_object(model, model_object):
    """Return the facts about one object as a dictionary."""
    size = get_object_size(model_object)
    return {
        "id": str(model_object.Attributes.ObjectId),
        "name": model_object.Attributes.Name,
        "layer": get_layer_name(model, model_object),
        "type": model_object.Geometry.ObjectType.name,
        "width": size["width"],
        "depth": size["depth"],
        "height": size["height"],
    }


def list_layers(model):
    """Return every layer with the number of objects directly on it."""
    object_counts = {}
    for layer in model.Layers:
        object_counts[layer.Index] = 0

    for model_object in get_placed_objects(model):
        layer_index = model_object.Attributes.LayerIndex
        if layer_index in object_counts:
            object_counts[layer_index] = object_counts[layer_index] + 1

    layers = []
    for layer in model.Layers:
        layers.append(
            {"name": layer.FullPath, "object_count": object_counts[layer.Index]}
        )
    return layers


def get_model_summary(model):
    """Return the units, the number of objects and the objects per layer."""
    return {
        "units": model.Settings.ModelUnitSystem.name,
        "object_count": len(get_placed_objects(model)),
        "layers": list_layers(model),
    }


def check_layer_exists(model, layer_name):
    """Raise ModelFileError if the model has no layer with this full name."""
    existing_names = []
    for layer in model.Layers:
        existing_names.append(layer.FullPath)

    if layer_name not in existing_names:
        raise ModelFileError(
            f"Unknown layer: '{layer_name}'. "
            f"Layers in this model: {', '.join(existing_names)}."
        )


def list_objects(model, layer_name=None, limit=DEFAULT_OBJECT_LIMIT):
    """Return up to `limit` objects, and how many matched in total."""
    if limit < 1:
        raise ModelFileError("The limit must be 1 or more.")
    if layer_name is not None:
        check_layer_exists(model, layer_name)

    matching_count = 0
    described_objects = []
    for model_object in get_placed_objects(model):
        if layer_name is not None and get_layer_name(model, model_object) != layer_name:
            continue
        matching_count = matching_count + 1
        if len(described_objects) < limit:
            described_objects.append(describe_object(model, model_object))

    return {"matching_count": matching_count, "objects": described_objects}
