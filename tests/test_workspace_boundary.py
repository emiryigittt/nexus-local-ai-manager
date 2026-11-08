"""P0 — lock the workspace boundary before anything else changes.

``ProjectWorkspace`` is the only thing standing between an HTTP caller and the
rest of the disk, and its whole guarantee lives in ``_safe_resolve``. These
tests pin the behaviour that already exists so later refactors cannot widen it
by accident; none of them change the implementation.
"""

import os
from pathlib import Path

import pytest

from backend.project_workspace import ProjectWorkspace, _safe_resolve


def _outside_file(tmp_path: Path) -> Path:
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    return outside


@pytest.fixture()
def workspace(tmp_path):
    root = tmp_path / "ws"
    root.mkdir()
    (root / "notes.md").write_text("# inside", encoding="utf-8")
    return ProjectWorkspace(root)


@pytest.mark.parametrize(
    "relative",
    [
        "../outside.txt",
        "..\\outside.txt",
        "nested/../../outside.txt",
        "./../outside.txt",
    ],
)
def test_dot_dot_traversal_is_refused(workspace, relative):
    with pytest.raises(PermissionError):
        workspace.read_file(relative)


def test_absolute_path_outside_root_is_refused(workspace, tmp_path):
    outside = _outside_file(tmp_path)
    with pytest.raises(PermissionError):
        workspace.read_file(str(outside))
    with pytest.raises(PermissionError):
        _safe_resolve(workspace.root, str(outside))


def test_sibling_directory_with_shared_prefix_is_refused(workspace, tmp_path):
    # "ws-evil" starts with "ws", so a naive string prefix check would allow it.
    evil = tmp_path / "ws-evil"
    evil.mkdir()
    (evil / "payload.txt").write_text("nope", encoding="utf-8")
    with pytest.raises(PermissionError):
        workspace.read_file("../ws-evil/payload.txt")


def test_root_itself_resolves_but_is_not_a_readable_file(workspace):
    assert _safe_resolve(workspace.root, "") == workspace.root.resolve()
    with pytest.raises(FileNotFoundError):
        workspace.read_file(".")


def test_nested_relative_path_inside_root_is_allowed(workspace):
    nested = workspace.root / "src" / "pkg"
    nested.mkdir(parents=True)
    (nested / "mod.py").write_text("print('ok')", encoding="utf-8")

    assert workspace.read_file("src/pkg/mod.py") == "print('ok')"
    assert _safe_resolve(workspace.root, "src/pkg/mod.py") == (nested / "mod.py").resolve()


def test_apply_changes_cannot_create_a_file_outside_root(workspace, tmp_path):
    target = tmp_path / "planted.txt"
    with pytest.raises(PermissionError):
        workspace.apply_changes("../planted.txt", "planted")
    assert not target.exists()


def test_symlink_escape_is_refused(workspace, tmp_path):
    outside = _outside_file(tmp_path)
    link = workspace.root / "escape.txt"
    try:
        os.symlink(outside, link)
    except (OSError, NotImplementedError):  # Windows without the privilege
        pytest.skip("symlink creation is not permitted in this environment")

    with pytest.raises(PermissionError):
        workspace.read_file("escape.txt")
    with pytest.raises(PermissionError):
        workspace.apply_changes("escape.txt", "overwritten")
    assert outside.read_text(encoding="utf-8") == "secret"


def test_missing_workspace_directory_still_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        ProjectWorkspace(tmp_path / "absent")
