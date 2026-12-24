"""The MCP server. It connects the file-reading code to an AI agent."""

import os
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from rhino_model_mcp import model_checks, model_reader
from rhino_model_mcp.errors import ModelFileError
from rhino_model_mcp.path_guard import get_safe_model_path

FOLDER_VARIABLE = "RHINO_MODELS_FOLDER"

# Tells the client that these tools never change anything.
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)

mcp = MCPServer(
    "rhino-model-mcp",
    instructions=(
        "Reads Rhino .3dm files. Give each tool a file path relative to the "
        "models folder, such as 'sample.3dm'. All sizes are in the units "
        "that get_model_summary returns."
    ),
)


def get_models_folder():
    """Return the one folder that the server may read from."""
    folder_text = os.environ.get(FOLDER_VARIABLE, "")
    if folder_text == "":
        raise ModelFileError(f"Set {FOLDER_VARIABLE} to the folder with your models.")
    if not Path(folder_text).is_dir():
        raise ModelFileError(f"{FOLDER_VARIABLE} is not a folder: '{folder_text}'.")
    return folder_text


def open_requested_model(file_path):
    """Check the path, then open the model."""
    safe_path = get_safe_model_path(get_models_folder(), file_path)
    return model_reader.open_model(safe_path)


@mcp.tool(annotations=READ_ONLY)
def get_model_summary(file_path: str) -> dict[str, Any]:
    """Get the units, the number of objects and the objects per layer of a .3dm file."""
    try:
        model = open_requested_model(file_path)
        return model_reader.get_model_summary(model)
    except ModelFileError as error:
        raise ToolError(str(error))


@mcp.tool(annotations=READ_ONLY)
def list_layers(file_path: str) -> list[dict[str, Any]]:
    """List every layer of a .3dm file with the number of objects directly on it."""
    try:
        model = open_requested_model(file_path)
        return model_reader.list_layers(model)
    except ModelFileError as error:
        raise ToolError(str(error))


@mcp.tool(annotations=READ_ONLY)
def list_objects(
    file_path: str,
    layer_name: str | None = None,
    limit: int = model_reader.DEFAULT_OBJECT_LIMIT,
) -> dict[str, Any]:
    """List objects in a .3dm file with id, name, layer, type, width, depth and height.

    layer_name is the full name from list_layers, such as 'Building::Walls'.
    It does not include objects on sub-layers.
    matching_count is the total number of matches. If it is higher than the
    number of objects returned, the list was cut off by the limit.
    Width, depth and height are None for placed blocks: their size is unknown.
    """
    try:
        model = open_requested_model(file_path)
        return model_reader.list_objects(model, layer_name, limit)
    except ModelFileError as error:
        raise ToolError(str(error))


@mcp.tool(annotations=READ_ONLY)
def find_model_problems(file_path: str) -> dict[str, Any]:
    """Find common mistakes in a .3dm file.

    Reports unnamed objects, objects on the Default layer, empty layers,
    objects with no size and objects that share the same name.
    Each problem has total_count, was_cut_off and items. items holds at most 50.
    If was_cut_off is true, items is not complete: give total_count and tell the
    user that only the first items are shown.
    """
    try:
        model = open_requested_model(file_path)
        return model_checks.find_model_problems(model)
    except ModelFileError as error:
        raise ToolError(str(error))


def main():
    """Start the server, or stop with a clear message if the folder is not set."""
    try:
        get_models_folder()
    except ModelFileError as error:
        raise SystemExit(str(error))
    mcp.run()


if __name__ == "__main__":
    main()
