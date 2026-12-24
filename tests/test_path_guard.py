"""Tests for the rules that decide which files may be opened."""

import pytest

from rhino_model_mcp.errors import ModelFileError
from rhino_model_mcp.path_guard import get_safe_model_path


@pytest.fixture
def models_folder(tmp_path):
    """A folder with one allowed file, next to a secret file outside it."""
    folder = tmp_path / "models"
    folder.mkdir()
    (folder / "house.3dm").write_text("test")
    (folder / "notes.txt").write_text("test")
    (tmp_path / "secret.3dm").write_text("test")
    return folder


def test_file_inside_folder_is_allowed(models_folder):
    safe_path = get_safe_model_path(models_folder, "house.3dm")
    assert safe_path == (models_folder / "house.3dm").resolve()


def test_file_in_subfolder_is_allowed(models_folder):
    subfolder = models_folder / "old"
    subfolder.mkdir()
    (subfolder / "barn.3dm").write_text("test")
    safe_path = get_safe_model_path(models_folder, "old/barn.3dm")
    assert safe_path.name == "barn.3dm"


def test_uppercase_extension_is_allowed(models_folder):
    (models_folder / "TOWER.3DM").write_text("test")
    safe_path = get_safe_model_path(models_folder, "TOWER.3DM")
    assert safe_path.name == "TOWER.3DM"


def test_two_dots_cannot_leave_folder(models_folder):
    with pytest.raises(ModelFileError, match="Access denied"):
        get_safe_model_path(models_folder, "../secret.3dm")


def test_absolute_path_cannot_leave_folder(models_folder):
    secret_path = models_folder.parent / "secret.3dm"
    with pytest.raises(ModelFileError, match="Access denied"):
        get_safe_model_path(models_folder, str(secret_path))


def test_symlink_cannot_leave_folder(models_folder):
    link_path = models_folder / "link.3dm"
    link_path.symlink_to(models_folder.parent / "secret.3dm")
    with pytest.raises(ModelFileError, match="Access denied"):
        get_safe_model_path(models_folder, "link.3dm")


def test_folder_with_similar_name_is_outside(models_folder):
    similar_folder = models_folder.parent / "models-private"
    similar_folder.mkdir()
    (similar_folder / "secret.3dm").write_text("test")
    with pytest.raises(ModelFileError, match="Access denied"):
        get_safe_model_path(models_folder, "../models-private/secret.3dm")


def test_wrong_file_type(models_folder):
    with pytest.raises(ModelFileError, match="Wrong file type"):
        get_safe_model_path(models_folder, "notes.txt")


def test_missing_file(models_folder):
    with pytest.raises(ModelFileError, match="File not found"):
        get_safe_model_path(models_folder, "missing.3dm")


def test_invalid_characters_give_a_clear_error(models_folder):
    null_character = "\0"
    broken_unicode = "\ud800"
    for invalid_character in [null_character, broken_unicode]:
        with pytest.raises(ModelFileError, match="Invalid path"):
            get_safe_model_path(models_folder, f"house{invalid_character}.3dm")


def test_too_long_file_name_gives_a_clear_error(models_folder):
    long_name = "x" * 5000 + ".3dm"
    with pytest.raises(ModelFileError, match="too long"):
        get_safe_model_path(models_folder, long_name)


def test_file_without_permission_gives_a_clear_error(models_folder, monkeypatch):
    def refuse_access(path, **options):
        raise PermissionError("test")

    monkeypatch.setattr("pathlib.Path.is_file", refuse_access)
    with pytest.raises(ModelFileError, match="no permission"):
        get_safe_model_path(models_folder, "house.3dm")
