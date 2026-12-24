"""Finds common mistakes in a Rhino model. One function per check."""

from rhino_model_mcp.model_reader import (
    describe_object,
    get_layer_name,
    get_object_size,
    get_placed_objects,
    is_block,
    list_layers,
)

DEFAULT_LAYER_NAME = "Default"
SMALLEST_REAL_SIZE = 0.000001
PROBLEM_ITEM_LIMIT = 50


def find_unnamed_objects(model):
    """Return objects whose name is empty or only spaces."""
    unnamed_objects = []
    for model_object in get_placed_objects(model):
        if model_object.Attributes.Name.strip() == "":
            unnamed_objects.append(describe_object(model, model_object))
    return unnamed_objects


def find_objects_on_default_layer(model):
    """Return objects that nobody moved to a proper layer."""
    objects_on_default_layer = []
    for model_object in get_placed_objects(model):
        if get_layer_name(model, model_object) == DEFAULT_LAYER_NAME:
            objects_on_default_layer.append(describe_object(model, model_object))
    return objects_on_default_layer


def get_parent_layer_ids(model):
    """Return the id of every layer that has at least one sub-layer."""
    parent_layer_ids = []
    for layer in model.Layers:
        parent_layer_ids.append(layer.ParentLayerId)
    return parent_layer_ids


def find_empty_layers(model):
    """Return names of layers with no objects and no sub-layers."""
    object_counts = {}
    for layer_facts in list_layers(model):
        object_counts[layer_facts["name"]] = layer_facts["object_count"]

    parent_layer_ids = get_parent_layer_ids(model)
    empty_layer_names = []
    for layer in model.Layers:
        # An empty Default layer is good: everything was moved to a proper layer.
        if layer.FullPath == DEFAULT_LAYER_NAME:
            continue
        # A parent layer often only groups its sub-layers.
        if layer.Id in parent_layer_ids:
            continue
        if object_counts[layer.FullPath] == 0:
            empty_layer_names.append(layer.FullPath)
    return empty_layer_names


def has_no_size(model_object):
    """Return True if the object has no width, no depth and no height."""
    # rhino3dm cannot measure a placed block, so we do not know its size.
    if is_block(model_object):
        return False

    size = get_object_size(model_object)
    if size["width"] is None:
        return True
    largest_size = max(size["width"], size["depth"], size["height"])
    return largest_size < SMALLEST_REAL_SIZE


def find_objects_with_no_size(model):
    """Return objects that take up no space, such as single points."""
    objects_with_no_size = []
    for model_object in get_placed_objects(model):
        if has_no_size(model_object):
            objects_with_no_size.append(describe_object(model, model_object))
    return objects_with_no_size


def count_object_names(model):
    """Return how many objects use each name. Unnamed objects are left out."""
    name_counts = {}
    for model_object in get_placed_objects(model):
        name = model_object.Attributes.Name.strip()
        if name == "":
            continue
        if name not in name_counts:
            name_counts[name] = 0
        name_counts[name] = name_counts[name] + 1
    return name_counts


def find_objects_with_duplicate_names(model):
    """Return objects that share their name with another object."""
    name_counts = count_object_names(model)
    objects_with_duplicate_names = []
    for model_object in get_placed_objects(model):
        name = model_object.Attributes.Name.strip()
        if name == "":
            continue
        if name_counts[name] > 1:
            objects_with_duplicate_names.append(describe_object(model, model_object))
    return objects_with_duplicate_names


def limit_items(all_items):
    """Return the first items, the total count and whether the list was cut off."""
    first_items = []
    for item in all_items:
        if len(first_items) == PROBLEM_ITEM_LIMIT:
            break
        first_items.append(item)

    return {
        "total_count": len(all_items),
        "was_cut_off": len(all_items) > PROBLEM_ITEM_LIMIT,
        "items": first_items,
    }


def find_model_problems(model):
    """Run every check and return a limited list for each problem."""
    all_problems = {
        "unnamed_objects": find_unnamed_objects(model),
        "objects_on_default_layer": find_objects_on_default_layer(model),
        "empty_layers": find_empty_layers(model),
        "objects_with_no_size": find_objects_with_no_size(model),
        "objects_with_duplicate_names": find_objects_with_duplicate_names(model),
    }

    limited_problems = {}
    for problem_name in all_problems:
        limited_problems[problem_name] = limit_items(all_problems[problem_name])
    return limited_problems
