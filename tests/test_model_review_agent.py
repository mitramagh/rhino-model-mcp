"""Tests the agent without calling OpenAI.

A fake AI model plays a fixed script. The Agents SDK, the MCP server and the
sample file are all real.
"""

import asyncio
import json
import os
from pathlib import Path

import pytest

pytest.importorskip("agents", reason="install the 'agent' extra to run these tests")

import httpx2
import openai
from agents import ModelResponse, Usage
from agents.models.interface import Model
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

import model_review_agent
from model_review_agent import AgentRunError, ask_agent
from rhino_model_mcp.model_checks import find_unnamed_objects

MADE_UP_ID = "00000000-1111-2222-3333-444444444444"


class FakeModel(Model):
    """Returns prepared steps one by one. A step that is an error is raised."""

    def __init__(self, steps):
        self.steps = steps
        self.next_step = 0

    async def get_response(self, *args, **kwargs):
        step = self.steps[self.next_step]
        self.next_step = self.next_step + 1
        if isinstance(step, Exception):
            raise step
        return ModelResponse(output=[step], usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):
        raise NotImplementedError


def tool_step(tool_name, arguments):
    """A step in which the AI model asks for a tool call."""
    return ResponseFunctionToolCall(
        type="function_call",
        call_id=f"call-{tool_name}-{len(arguments)}",
        name=tool_name,
        arguments=json.dumps(arguments),
    )


def answer_step(can_answer, answer, object_ids):
    """A step in which the AI model gives its final answer."""
    fields = {"can_answer": can_answer, "answer": answer, "object_ids": object_ids}
    text = ResponseOutputText(
        type="output_text", text=json.dumps(fields), annotations=[]
    )
    return ResponseOutputMessage(
        id="message", type="message", role="assistant", status="completed", content=[text]
    )


def ask(steps, file_name="sample.3dm"):
    return asyncio.run(ask_agent(file_name, "test question", FakeModel(steps)))


PROBLEMS_STEP = tool_step("find_model_problems", {"file_path": "sample.3dm"})


@pytest.fixture(autouse=True)
def use_examples_folder(monkeypatch):
    monkeypatch.delenv("RHINO_MODELS_FOLDER", raising=False)


def test_answer_with_real_ids_is_accepted(sample_model):
    real_ids = []
    for unnamed_object in find_unnamed_objects(sample_model):
        real_ids.append(unnamed_object["id"])

    steps = [PROBLEMS_STEP, answer_step(True, "2 objects have no name.", real_ids)]
    review_answer, tool_calls = ask(steps)
    assert review_answer.object_ids == real_ids
    assert tool_calls[0]["tool_name"] == "find_model_problems"
    assert tool_calls[0]["arguments"] == {"file_path": "sample.3dm"}
    assert tool_calls[0]["failed"] is False


def test_made_up_id_is_rejected():
    steps = [PROBLEMS_STEP, answer_step(True, "This one.", [MADE_UP_ID])]
    with pytest.raises(AgentRunError, match="not in the file"):
        ask(steps)


def test_agent_can_recover_from_a_failed_tool_call():
    unknown_layer = {"file_path": "sample.3dm", "layer_name": "Walls"}
    steps = [
        tool_step("list_objects", unknown_layer),
        PROBLEMS_STEP,
        answer_step(True, "Done.", []),
    ]
    review_answer, tool_calls = ask(steps)
    assert review_answer.answer == "Done."
    assert tool_calls[0]["failed"] is True
    assert "Unknown layer" in tool_calls[0]["output"]
    assert tool_calls[1]["failed"] is False


def test_error_if_every_tool_call_fails():
    steps = [
        tool_step("list_layers", {"file_path": "missing.3dm"}),
        answer_step(False, "I cannot open it.", []),
    ]
    with pytest.raises(AgentRunError, match="File not found") as error:
        ask(steps, "missing.3dm")
    # The message must be plain text, not the raw data around it.
    assert "{" not in str(error.value)


def test_error_if_no_tool_was_called():
    with pytest.raises(AgentRunError, match="without calling a tool"):
        ask([answer_step(True, "Just guessing.", [])])


def test_turn_limit():
    steps = [PROBLEMS_STEP] * (model_review_agent.MAX_TURNS + 1)
    with pytest.raises(AgentRunError, match="6 turns"):
        ask(steps)


def test_no_internet():
    request = httpx2.Request("POST", "https://example.com")
    with pytest.raises(AgentRunError, match="internet"):
        ask([openai.APIConnectionError(request=request)])


def test_server_that_cannot_start(monkeypatch):
    monkeypatch.setenv("RHINO_MODELS_FOLDER", "/this/folder/does/not/exist")
    with pytest.raises(AgentRunError, match="did not start"):
        ask([])


def test_missing_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(AgentRunError, match="OPENAI_API_KEY is not set"):
        model_review_agent.check_api_key()


@pytest.fixture
def fake_env_file(monkeypatch, tmp_path):
    """Use a temporary .env file, so the tests never read the real one."""
    env_file_path = tmp_path / ".env"
    env_file_path.write_text("OPENAI_API_KEY=key-from-file\n")
    monkeypatch.setattr(model_review_agent, "ENV_FILE_PATH", env_file_path)
    # Setting the key first makes monkeypatch restore it after the test.
    monkeypatch.setenv("OPENAI_API_KEY", "key-from-terminal")


def test_env_file_is_in_the_main_project_folder():
    project_folder = Path(__file__).resolve().parent.parent
    assert model_review_agent.ENV_FILE_PATH == project_folder / ".env"


def test_key_is_loaded_from_env_file_in_any_folder(fake_env_file, monkeypatch, tmp_path):
    other_folder = tmp_path / "other"
    other_folder.mkdir()
    monkeypatch.chdir(other_folder)
    monkeypatch.delenv("OPENAI_API_KEY")
    model_review_agent.load_env_file()
    assert os.environ["OPENAI_API_KEY"] == "key-from-file"


def test_key_from_terminal_is_kept(fake_env_file):
    model_review_agent.load_env_file()
    assert os.environ["OPENAI_API_KEY"] == "key-from-terminal"
