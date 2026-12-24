"""Tests the tools the way an agent uses them: through an MCP client."""

import asyncio

import pytest
from mcp import Client

from rhino_model_mcp import server


@pytest.fixture(autouse=True)
def models_folder(monkeypatch, sample_path):
    """Point the server at the examples folder for every test in this file."""
    monkeypatch.setenv("RHINO_MODELS_FOLDER", str(sample_path.parent))


async def call_tool_async(tool_name, arguments):
    async with Client(server.mcp) as client:
        return await client.call_tool(tool_name, arguments)


def call_tool(tool_name, arguments):
    """Connect in memory, call one tool and return the result."""
    return asyncio.run(call_tool_async(tool_name, arguments))


async def list_tools_async():
    async with Client(server.mcp) as client:
        return await client.list_tools()


def test_four_read_only_tools_are_offered():
    tool_names = []
    for tool in asyncio.run(list_tools_async()).tools:
        tool_names.append(tool.name)
        assert tool.annotations.read_only_hint is True
    assert sorted(tool_names) == [
        "find_model_problems",
        "get_model_summary",
        "list_layers",
        "list_objects",
    ]


def test_get_model_summary():
    result = call_tool("get_model_summary", {"file_path": "sample.3dm"})
    assert result.is_error is False
    assert result.structured_content["units"] == "Meters"
    assert result.structured_content["object_count"] == 12


def test_list_layers():
    result = call_tool("list_layers", {"file_path": "sample.3dm"})
    # mcp puts a list inside a dictionary under the key "result".
    assert len(result.structured_content["result"]) == 6


def test_list_objects_with_filter_and_limit():
    arguments = {
        "file_path": "sample.3dm",
        "layer_name": "Building::Walls",
        "limit": 2,
    }
    result = call_tool("list_objects", arguments)
    assert result.structured_content["matching_count"] == 5
    assert len(result.structured_content["objects"]) == 2


def test_find_model_problems():
    result = call_tool("find_model_problems", {"file_path": "sample.3dm"})
    unnamed_objects = result.structured_content["unnamed_objects"]
    assert unnamed_objects["total_count"] == 2
    assert unnamed_objects["was_cut_off"] is False
    assert len(unnamed_objects["items"]) == 2


def test_agent_sees_path_error():
    result = call_tool("get_model_summary", {"file_path": "../pyproject.toml"})
    assert result.is_error is True
    assert "Access denied" in result.content[0].text


def test_agent_sees_invalid_path_error():
    result = call_tool("get_model_summary", {"file_path": "sample\0.3dm"})
    assert result.is_error is True
    assert "Invalid path" in result.content[0].text


def test_agent_sees_too_long_path_error():
    result = call_tool("get_model_summary", {"file_path": "x" * 5000 + ".3dm"})
    assert result.is_error is True
    assert "too long" in result.content[0].text


def test_agent_sees_unknown_layer_error():
    arguments = {"file_path": "sample.3dm", "layer_name": "Roof"}
    result = call_tool("list_objects", arguments)
    assert result.is_error is True
    assert "Unknown layer" in result.content[0].text


def test_server_does_not_start_without_folder(monkeypatch):
    monkeypatch.delenv("RHINO_MODELS_FOLDER")
    with pytest.raises(SystemExit, match="RHINO_MODELS_FOLDER"):
        server.main()
