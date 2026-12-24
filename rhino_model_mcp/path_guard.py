"""Decides whether a requested file may be opened."""

from pathlib import Path

from rhino_model_mcp.errors import ModelFileError


def get_safe_model_path(models_folder, requested_path):
    """Return the full path of a .3dm file, or raise ModelFileError."""
    # resolve() removes every ".." and follows symlinks, so we check the real location.
    real_folder = Path(models_folder).resolve()
    try:
        real_path = (real_folder / requested_path).resolve()
    except ValueError:
        # The path is left out of the message, because it cannot be shown safely.
        raise ModelFileError(
            "Invalid path: it contains a character that is not allowed in a file path."
        )

    # This check comes first, so we never reveal which files exist outside the folder.
    if not real_path.is_relative_to(real_folder):
        raise ModelFileError(
            f"Access denied: '{requested_path}' is outside the models folder."
        )

    if real_path.suffix.lower() != ".3dm":
        raise ModelFileError(
            f"Wrong file type: '{requested_path}' is not a .3dm file."
        )

    try:
        file_exists = real_path.is_file()
    except OSError:
        # The path is left out of the message, because it can be very long.
        raise ModelFileError(
            "Cannot check this path: it is too long, or you have no permission to read it."
        )

    if not file_exists:
        raise ModelFileError(
            f"File not found: '{requested_path}' is not in the models folder."
        )

    return real_path
