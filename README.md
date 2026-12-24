# rhino-model-mcp

Ask an AI agent questions about a Rhino `.3dm` file, without Rhino installed.

This is a small, read-only [MCP](https://modelcontextprotocol.io) server written in Python.

> **This is not a Rhino plugin.** It does not run inside Rhino and cannot see or
> control an open Rhino session. It reads saved `.3dm` files from disk.

## The problem

Architecture models collect small mistakes: objects without names, things left on
the Default layer, layers nobody uses. They cause trouble later, in schedules,
exports and handovers. Finding them usually means opening each file in Rhino and
looking.

With this server you can ask an AI agent instead. The agent calls tools that read
the real file, so it does not have to guess what is in it.

## How it works

```mermaid
flowchart TD
    You -->|question| Agent[Claude Code]
    Agent -->|tool call| Server[server.py<br>the MCP tools]
    Server --> Guard[path_guard.py<br>is this file allowed?]
    Server --> Reader[model_reader.py<br>opens the file, reads facts]
    Server --> Checks[model_checks.py<br>finds problems]
    Checks --> Reader
    Reader --> Library[rhino3dm]
    Library --> File[(.3dm file)]
```

Only `server.py` knows about MCP. The other files are plain Python, so they can be
tested without a server.

## Tools

| Tool | What it returns |
|---|---|
| `get_model_summary` | Units, number of objects, objects per layer |
| `list_layers` | Every layer with its object count |
| `list_objects` | Id, name, layer, type, width, depth and height. Optional layer filter and limit (default 50) |
| `find_model_problems` | Unnamed objects, objects on the Default layer, empty layers, objects with no size, objects that share a name. For each: the total count and at most 50 items |

## Install

You need Python 3.11 or newer and [Claude Code](https://code.claude.com). These
commands are for macOS and Linux.

```bash
git clone https://github.com/mitramagh/rhino-model-mcp.git
cd rhino-model-mcp
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

Connect it to Claude Code. Run this inside the project folder:

```bash
claude mcp add rhino-model-mcp \
  -e RHINO_MODELS_FOLDER="$PWD/examples" \
  -- "$PWD/.venv/bin/python" -m rhino_model_mcp.server
```

Start a new Claude Code session in the same folder and type `/mcp` to check the
connection. To read your own models, set `RHINO_MODELS_FOLDER` to their folder.

## Example conversation

From a real Claude Code session, shortened. `examples/sample.3dm` is a small
building with a few deliberate mistakes.

> **You:** Which objects in sample.3dm have no name, and which layer are they on?
>
> *The agent calls `find_model_problems` and `list_objects`.*
>
> **Agent:** Two of the 12 objects in `sample.3dm` have no name:
>
> | Layer | Type | Size (W × D × H, model units) |
> |---|---|---|
> | `Building::Walls` | Brep | 0.2 × 7.6 × 3 |
> | `Building::Columns` | Brep | 0.3 × 0.3 × 3 |

## Ask from the terminal

`agent/model_review_agent.py` is a small agent built with the OpenAI Agents SDK. It
uses the same MCP server and needs your own OpenAI API key. Using it costs money.

```bash
.venv/bin/pip install -e ".[agent,dev]"
cp -n .env.example .env   # then open .env and add your key
.venv/bin/python agent/model_review_agent.py sample.3dm "Which objects have no name?"
```

The key is read from `.env` in the main project folder, whichever folder you run the
command from. A key that is already set in your terminal is used first. Git ignores
`.env`, so never put a real key in `.env.example`.

It prints the answer, the object ids as evidence and the tools it called. If the
file does not hold the answer, it says so. An id that no tool returned is rejected.
It reads from `examples/`, unless you set `RHINO_MODELS_FOLDER`.

To check the agent, run 8 questions with known answers, about 16 to 24 API calls:

```bash
.venv/bin/python agent/evaluate_agent.py
```

## Evaluation results

On 23 December 2026, the agent passed 8 of 8 questions in each of three full runs,
using the model `gpt-5.6-luna`. Six questions have known answers. The other two
cannot be answered from the file, and the agent has to say so.

This is a small test on one small sample model. It does not prove that the agent is
right on large project files.

## Safety

- **Read-only.** No tool writes to a file. A test compares the sample file's bytes
  before and after reading. Only `examples/create_sample.py` writes a `.3dm` file,
  and the server never runs it.
- **One folder.** The server only opens `.3dm` files inside `RHINO_MODELS_FOLDER`.
  Paths with `..`, absolute paths and symlinks that lead outside are blocked.
- **What the AI sees.** The file itself is not sent to the AI, but the tool results
  are: names, layers, ids and sizes. Consider this before using confidential models.

## Limits

- **Saved files only.** Unsaved changes in Rhino are not visible.
- **Sizes follow the X, Y and Z axes.** A rotated wall gets the size of the box
  around it, not its real length and thickness.
- **Placed blocks have no size.** They are listed, but their width, depth and
  height are empty, and the "no size" check skips them.
- **Simple rules.** Every single point counts as "no size", even one placed on
  purpose. Only a layer named exactly `Default` counts as the default layer.
- **The layer filter does not include sub-layers.**
- **At most 50 items per problem.** `find_model_problems` always gives the total
  count and says when a list was cut off, but it cannot return the rest.
- **Lightly tested.** So far it has been tested on macOS with Python 3.13 and small
  generated models, not on large project files.

## Built with

- [rhino3dm](https://github.com/mcneel/rhino3dm) 9.2.0, McNeel's library for reading `.3dm` files
- [mcp](https://github.com/modelcontextprotocol/python-sdk) 2.4.1, the official MCP Python SDK
- [openai-agents](https://github.com/openai/openai-agents-python) 0.29.0, only for the terminal agent
- [python-dotenv](https://github.com/theskumar/python-dotenv) 1.2.4, only for the terminal agent
- [pytest](https://docs.pytest.org) 9.2.0
