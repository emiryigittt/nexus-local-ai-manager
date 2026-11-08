from fastapi.testclient import TestClient

from backend.main import app
from backend.providers import detect_model_capabilities, explain_connection_error
from backend.templates import list_templates
from backend.user_settings import SettingsStore, UserPreferences


def test_detect_model_capabilities_heuristics():
    # Vision models
    vision_model = detect_model_capabilities("llava-v1.6-34b")
    assert vision_model["vision"] is True
    assert vision_model["fast"] is False

    # Coding & tools models
    coder_model = detect_model_capabilities("qwen2.5-coder-7b-instruct")
    assert coder_model["tools"] is True
    assert coder_model["estimated_context_length"] == 131072

    # Fast / lightweight models
    small_model = detect_model_capabilities("gemma-2-2b")
    assert small_model["fast"] is True

    # Standard model
    base_model = detect_model_capabilities("generic-base-model")
    assert base_model["vision"] is False
    assert base_model["tools"] is False


def test_explain_connection_error():
    # LM Studio port 1234
    lm_err = explain_connection_error("ConnectError: [WinError 10061] No connection", "http://127.0.0.1:1234/v1")
    assert "LM Studio" in lm_err
    assert "Start Server" in lm_err

    # Ollama port 11434
    ollama_err = explain_connection_error("connection refused", "http://127.0.0.1:11434")
    assert "Ollama" in ollama_err
    assert "ollama serve" in ollama_err

    # Timeout
    timeout_err = explain_connection_error("ReadTimeout: Request timed out", "http://127.0.0.1:8000")
    assert "zaman aşımı" in timeout_err or "yanıt süresi" in timeout_err


def test_templates_catalog():
    templates = list_templates()
    assert len(templates) >= 5
    ids = [t["id"] for t in templates]
    assert "code_review" in ids
    assert "deep_research" in ids
    assert "architecture" in ids


def test_api_templates_and_capabilities_endpoints():
    client = TestClient(app)

    # 1. Templates route
    tpl_resp = client.get("/api/v1/templates")
    assert tpl_resp.status_code == 200
    assert len(tpl_resp.json()) >= 5

    # 2. Capabilities route
    cap_resp = client.get("/api/v1/models/capabilities?model_id=qwen2.5-coder-7b-instruct")
    assert cap_resp.status_code == 200
    data = cap_resp.json()
    assert data["tools"] is True
    assert data["model_id"] == "qwen2.5-coder-7b-instruct"


def test_api_settings_export_and_import(monkeypatch, tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    prefs = UserPreferences.defaults()
    prefs.theme = "light"
    prefs.accent_color = "#112233"
    store.save(prefs)
    monkeypatch.setattr("backend.main.settings_store", store)

    client = TestClient(app)

    # 1. Export settings
    export_resp = client.get("/api/v1/settings/export")
    assert export_resp.status_code == 200
    exported_data = export_resp.json()
    assert exported_data["format"] == "nexus_settings_export"
    assert exported_data["preferences"]["theme"] == "light"

    # 2. Import modified settings
    exported_data["preferences"]["theme"] = "dark"
    exported_data["preferences"]["accent_color"] = "#445566"
    import_resp = client.post("/api/v1/settings/import", json=exported_data)
    assert import_resp.status_code == 200
    assert import_resp.json()["status"] == "imported"

    # Verify store has the new imported settings
    reloaded = store.load()
    assert reloaded.theme == "dark"
    assert reloaded.accent_color == "#445566"

    # 3. Invalid import rejected with 422
    bad_resp = client.post("/api/v1/settings/import", json="not-a-dict")
    assert bad_resp.status_code == 422
