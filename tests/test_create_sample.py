"""Tests that sample files can be shared without giving away personal details."""

import create_sample
from rhino_model_mcp import model_reader


def contains_text(file_bytes, text):
    """Look for the text in both ways that a .3dm file can store it."""
    return text.encode("utf-8") in file_bytes or text.encode("utf-16-le") in file_bytes


def test_saved_file_does_not_contain_its_path(tmp_path):
    path = tmp_path / "sample.3dm"
    create_sample.save_model(create_sample.create_sample_model(), path)

    assert not contains_text(path.read_bytes(), tmp_path.name)
    model = model_reader.open_model(path)
    assert model_reader.get_model_summary(model)["object_count"] == 12


def test_committed_sample_does_not_contain_a_home_folder():
    file_bytes = create_sample.SAMPLE_PATH.read_bytes()
    assert not contains_text(file_bytes, "/Users/")
    assert not contains_text(file_bytes, "/home/")
