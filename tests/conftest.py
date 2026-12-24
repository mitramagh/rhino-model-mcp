"""Shared test setup. pytest loads this file automatically."""

from pathlib import Path

import pytest

from rhino_model_mcp.model_reader import open_model

EXAMPLES_FOLDER = Path(__file__).parent.parent / "examples"


@pytest.fixture
def sample_path():
    return EXAMPLES_FOLDER / "sample.3dm"


@pytest.fixture
def sample_model(sample_path):
    return open_model(sample_path)
