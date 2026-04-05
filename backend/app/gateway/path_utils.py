"""Shared path resolution for thread virtual paths (e.g. mnt/user-data/outputs/...)."""

import re
from pathlib import Path

from fastapi import HTTPException

from deerflow.config.paths import get_paths

_THREAD_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def validate_thread_id(thread_id: str) -> None:
    """Validate thread_id format. Raises HTTPException 422 on invalid format."""
    if not _THREAD_ID_PATTERN.match(thread_id):
        raise HTTPException(status_code=422, detail="Invalid thread_id format")


def resolve_thread_virtual_path(thread_id: str, virtual_path: str) -> Path:
    """Resolve a virtual path to the actual filesystem path under thread user-data.

    Args:
        thread_id: The thread ID.
        virtual_path: The virtual path as seen inside the sandbox
                      (e.g., /mnt/user-data/outputs/file.txt).

    Returns:
        The resolved filesystem path.

    Raises:
        HTTPException: If the path is invalid or outside allowed directories.
    """
    try:
        return get_paths().resolve_virtual_path(thread_id, virtual_path)
    except ValueError as e:
        status = 403 if "traversal" in str(e) else 400
        raise HTTPException(status_code=status, detail="Path resolution failed")
