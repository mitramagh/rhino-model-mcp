# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A read-only MCP server that lets an AI agent inspect saved Rhino `.3dm` files through `rhino3dm`, plus a terminal agent (OpenAI Agents SDK) that uses the server. It is not a Rhino plugin and never talks to a running Rhino.

## Commands

```bash
.venv/bin/pip install -e ".[agent,dev]"        # without "agent", the agent tests are skipped
.venv/bin/python -m pytest -q                  # all tests, offline
.venv/bin/python -m pytest tests/test_path_guard.py::test_missing_file   # one test

# These call the OpenAI API and cost money. The key is read from .env.
.venv/bin/python agent/model_review_agent.py sample.3dm "Which objects have no name?"
.venv/bin/python agent/evaluate_agent.py       # 8 questions, about 16 to 24 API calls

# The server by itself (stdio). It refuses to start without the folder variable.
RHINO_MODELS_FOLDER="$PWD/examples" .venv/bin/python -m rhino_model_mcp.server
```

There is no linter or build step. Dependencies are pinned to exact versions in `pyproject.toml`.

## Architecture

**Server (`rhino_model_mcp/`).** Only `server.py` knows about MCP; the other modules are plain Python that take a `rhino3dm` model and return dictionaries. Each tool call goes `path_guard` (may this file be opened?) → `model_reader.open_model` → a function in `model_reader` or `model_checks`. The file is opened again on every call.

**Errors.** Anything the user or agent can fix is raised as `ModelFileError`, and each tool in `server.py` turns it into a `ToolError`. Any other exception reaches the agent only as "Error executing tool ...", so convert expected failures to `ModelFileError`.

**Path guard.** The order of checks matters: "outside the folder" comes before file type and existence, so the server never reveals which files exist elsewhere.

**Tool docstrings are the agent's instructions.** They are sent to the AI model, so update them when a return value changes. Lists that can be long return a total next to a limited list: `matching_count` in `list_objects`, and `total_count` / `was_cut_off` / `items` for each problem in `find_model_problems`.

**Agent (`agent/`).** `model_review_agent.py` starts the server as a separate process with `MCPServerStdio`. The instructions tell the model to use only tool facts, and the code checks part of this after the run: at least one tool call must have succeeded, and every object id in the answer must appear in a tool output. `AgentRunError` plays the role that `ModelFileError` plays in the server. The agent does not import the server package, only starts it.

## Things that are easy to break

- **`rhino3dm` quirks:** `File3dm.Read` returns `None` for unreadable files instead of raising. Placed blocks have no measurable size, so their width, depth and height are `None`, which must not count as "no size". Shapes stored inside block definitions also appear in `model.Objects`; use `get_placed_objects`.
- **Saving `.3dm` files:** `model.Write` stores the full path of the computer inside the file. `create_sample.py` uses `ToByteArray` instead, because the sample is public.
- **Do not regenerate `examples/sample.3dm` without a reason.** Its object ids change each time, and `QUESTIONS` in `evaluate_agent.py` contains them. A test compares the two.
- **Evaluation:** ask all questions inside one `asyncio.run`. The SDK reuses its connection to OpenAI, which breaks in a new event loop.
- **Tests must not read the real `.env`.** Point `model_review_agent.ENV_FILE_PATH` to a temporary file. Agent tests use `FakeModel` in place of OpenAI, while the SDK, the MCP server and the sample file are real.
- `agent/` and `examples/` are not packages. Tests import from them through `pythonpath` in `pyproject.toml`.

## Code style

- Plain `for` loops, small functions and full, descriptive variable names.
- Short docstrings and comments in simple English. Comments explain why.
- The README lists tools, limits and pinned versions. Update it when one of these changes.
