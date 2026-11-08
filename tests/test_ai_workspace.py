import pytest
from fastapi.testclient import TestClient

from backend.agent_task import decompose_goal
from backend.hardware import get_hardware_info
from backend.main import app
from backend.model_router import classify_task, select_model_for_task
from backend.project_workspace import ProjectWorkspace


def test_project_workspace_file_operations(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    sub = root / "src"
    sub.mkdir()
    file_a = sub / "app.py"
    file_a.write_text("print('hello')", encoding="utf-8")

    ws = ProjectWorkspace(root)

    # 1. List tree
    tree = ws.list_tree()
    paths = [item["path"] for item in tree]
    assert "src" in paths
    assert "src/app.py" in paths

    # 2. Read file
    content = ws.read_file("src/app.py")
    assert content == "print('hello')"

    # 3. Path traversal protection
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    with pytest.raises(PermissionError):
        ws.read_file("../outside.txt")

    # 4. Preview diff
    diff = ws.preview_diff("src/app.py", "print('hello world')\n")
    assert "-print('hello')" in diff
    assert "+print('hello world')" in diff

    # 5. Apply changes
    result = ws.apply_changes("src/app.py", "print('hello world')")
    assert result["created"] is False
    assert file_a.read_text(encoding="utf-8") == "print('hello world')"


def test_model_router_classification_and_selection():
    # Coding classification
    code_task = classify_task("Bu fonksiyon için unit test yazar mısın? def add(a, b): return a + b")
    assert code_task["category"] == "coding"
    assert code_task["is_code"] is True

    # Reasoning classification
    reason_task = classify_task("Monolitik ve mikroservis mimarisini adım adım karşılaştır ve analiz et.")
    assert reason_task["category"] == "reasoning"

    # Creative classification
    creative_task = classify_task("Gelecekte geçen bir bilimkurgu hikayesi yaz.")
    assert creative_task["category"] == "creative"

    # Model selection for coding
    models = ["llama-3.2-3b", "qwen2.5-coder-7b-instruct", "mistral-7b"]
    choice = select_model_for_task("coding", models)
    assert choice["selected_model"] == "qwen2.5-coder-7b-instruct"

    # Model selection for general chat
    general_choice = select_model_for_task("general", models)
    assert general_choice["selected_model"] == "llama-3.2-3b"


def test_agent_goal_decomposition():
    coding_plan = decompose_goal("Projedeki kimlik doğrulama hatasını düzelt ve test et.")
    assert len(coding_plan.steps) == 4
    types = [step.action_type for step in coding_plan.steps]
    assert types == ["research", "plan", "code", "verify"]

    general_plan = decompose_goal("Yapay zekanın eğitimdeki geleceği hakkında bir makale hazırla.")
    assert len(general_plan.steps) == 4


def test_hardware_info():
    info = get_hardware_info()
    assert info["cpu_count"] >= 1
    assert "process_rss_mb" in info
    assert "gpu" in info


def test_workspace_and_ai_endpoints(tmp_path, monkeypatch):
    from backend import main as backend_main
    from backend.tool_registry import tool_registry
    from backend.tool_security import ToolExecutor, ToolSecurityStore

    root = tmp_path / "test_project"
    root.mkdir()
    readme = root / "README.md"
    readme.write_text("# Test Project", encoding="utf-8")

    store = ToolSecurityStore(tmp_path / "security.db")
    store.add_scope(str(root))  # Stands in for an approved scope grant.
    monkeypatch.setattr(backend_main, "tool_security_store", store)
    monkeypatch.setattr(backend_main, "tool_executor", ToolExecutor(store, tool_registry))

    client = TestClient(app)

    # 1. Hardware endpoint
    hw_resp = client.get("/api/v1/system/hardware")
    assert hw_resp.status_code == 200
    assert hw_resp.json()["cpu_count"] >= 1

    # 2. Router classify endpoint
    classify_resp = client.post("/api/v1/router/classify", json={"prompt": "def test_hello(): pass"})
    assert classify_resp.status_code == 200
    assert classify_resp.json()["category"] == "coding"

    # 3. Router select endpoint
    select_resp = client.post(
        "/api/v1/router/select",
        json={"task_category": "coding", "available_models": ["qwen2.5-coder-7b-instruct", "sample"]},
    )
    assert select_resp.status_code == 200
    assert select_resp.json()["selected_model"] == "qwen2.5-coder-7b-instruct"

    # 4. Agent decompose endpoint
    agent_resp = client.post("/api/v1/agent/decompose", json={"goal": "Refactor codebase"})
    assert agent_resp.status_code == 200
    assert len(agent_resp.json()["steps"]) == 4

    # 5. Workspace tree endpoint
    tree_resp = client.get(f"/api/v1/workspace/tree?root={root}")
    assert tree_resp.status_code == 200
    assert any(item["name"] == "README.md" for item in tree_resp.json())

    # 6. Workspace file endpoint
    file_resp = client.get(f"/api/v1/workspace/file?root={root}&file=README.md")
    assert file_resp.status_code == 200
    assert file_resp.json()["content"] == "# Test Project"

    # 7. Workspace diff endpoint
    diff_resp = client.post(
        "/api/v1/workspace/diff",
        json={"root": str(root), "path": "README.md", "content": "# Updated Project\n"},
    )
    assert diff_resp.status_code == 200
    assert "-# Test Project" in diff_resp.json()["diff"]

    # 8. Workspace apply endpoint now needs a server-issued, single-use ticket
    arguments = {"root": str(root), "path": "README.md", "content": "# Updated Project\n"}
    request = store.create_consent_request("local:workspace.write", arguments)
    ticket = store.approve_consent_request(request["request_id"])
    apply_resp = client.post(
        "/api/v1/workspace/apply",
        json={**arguments, "consent_token": ticket["consent_token"]},
    )
    assert apply_resp.status_code == 200
    assert readme.read_text(encoding="utf-8") == "# Updated Project\n"

    # 9. The same ticket cannot be spent twice
    replay_resp = client.post(
        "/api/v1/workspace/apply",
        json={**arguments, "consent_token": ticket["consent_token"]},
    )
    assert replay_resp.status_code == 403
