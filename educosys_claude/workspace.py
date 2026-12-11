"""Path boundary for trusted local CLI tools; public web routes never use these tools."""
import os
from pathlib import Path


def workspace_path(value: str) -> Path:
    root = Path(os.getenv("WORKSPACE_ROOT") or Path.cwd()).resolve()
    path = Path(value)
    path = (path if path.is_absolute() else root / path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Path is outside WORKSPACE_ROOT")
    if any(part in {".git", ".educosys", ".ssh"} or part.startswith(".env") for part in path.relative_to(root).parts):
        raise ValueError("Access to credentials and internal data is disabled")
    return path
