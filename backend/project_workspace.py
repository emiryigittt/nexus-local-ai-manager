"""Project workspace manager for repository inspection, diffing, and editing."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

EXCLUDED_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".pytest-tmp",
    ".idea",
    ".vscode",
    "dist",
    "build",
}

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg",
    ".mp3", ".wav", ".ogg", ".mp4", ".mov",
    ".exe", ".dll", ".so", ".dylib", ".bin", ".onnx", ".gguf",
    ".zip", ".tar", ".gz", ".7z", ".rar",
    ".pyc", ".pyo", ".pyd",
}


def _safe_resolve(root: Path, relative_path: str) -> Path:
    target = (root / relative_path).resolve()
    resolved_root = root.resolve()
    if target != resolved_root and resolved_root not in target.parents:
        raise PermissionError("Path traversal attempted: target is outside workspace root.")
    return target


class ProjectWorkspace:
    def __init__(self, root_dir: str | Path):
        self.root = Path(root_dir).expanduser().resolve()
        if not self.root.is_dir():
            raise FileNotFoundError(f"Workspace directory not found: {self.root}")

    def list_tree(self, max_depth: int = 4, max_files: int = 200) -> list[dict[str, Any]]:
        """Return a structured tree of files in the workspace."""
        results: list[dict[str, Any]] = []

        def _traverse(current: Path, depth: int) -> None:
            if depth > max_depth or len(results) >= max_files:
                return
            try:
                entries = sorted(current.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))
            except OSError:
                return

            for entry in entries:
                if len(results) >= max_files:
                    break
                if entry.name.casefold() in EXCLUDED_DIR_NAMES:
                    continue
                if entry.name.startswith(".") and entry.is_dir():
                    continue

                rel = str(entry.relative_to(self.root)).replace("\\", "/")
                is_dir = entry.is_dir()
                results.append({
                    "path": rel,
                    "name": entry.name,
                    "is_dir": is_dir,
                    "size": entry.stat().st_size if not is_dir else 0,
                    "extension": entry.suffix.lower() if not is_dir else "",
                })
                if is_dir:
                    _traverse(entry, depth + 1)

        _traverse(self.root, 1)
        return results

    def read_file(self, relative_path: str, max_bytes: int = 1_000_000) -> str:
        """Safely read a workspace text file."""
        target = _safe_resolve(self.root, relative_path)
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {relative_path}")
        if target.suffix.lower() in BINARY_EXTENSIONS:
            raise ValueError(f"Cannot read binary file: {target.name}")
        if target.stat().st_size > max_bytes:
            raise ValueError(f"File exceeds maximum size of {max_bytes} bytes.")

        return target.read_text(encoding="utf-8", errors="replace")

    def preview_diff(self, relative_path: str, new_content: str) -> str:
        """Generate unified diff without modifying the file."""
        target = _safe_resolve(self.root, relative_path)
        old_content = ""
        if target.is_file():
            old_content = target.read_text(encoding="utf-8", errors="replace")

        old_lines = old_content.splitlines(keepends=True)
        new_lines = new_content.splitlines(keepends=True)
        diff = difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{relative_path}",
            tofile=f"b/{relative_path}",
        )
        return "".join(diff)

    def apply_changes(self, relative_path: str, new_content: str) -> dict[str, Any]:
        """Apply changes to a file within workspace boundary."""
        target = _safe_resolve(self.root, relative_path)
        existed = target.is_file()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(new_content, encoding="utf-8")
        return {
            "path": relative_path,
            "created": not existed,
            "bytes_written": len(new_content.encode("utf-8")),
        }
