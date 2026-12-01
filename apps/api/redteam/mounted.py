"""Demo targets and the model gateway, mounted on the API for a hosted deploy."""

import importlib.util
from pathlib import Path
from urllib.parse import urlparse

from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]

_APPS: dict[str, object] | None = None


def _load(relative: str, name: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


def service_apps() -> dict:
    global _APPS
    if _APPS is None:
        _APPS = {
            "/api/svc/harbor": _load("services/demo-chatbot/main.py", "adversa_harbor"),
            "/api/svc/policy": _load("services/demo-rag/main.py", "adversa_policy"),
            "/api/svc/clerk": _load("services/demo-agent/main.py", "adversa_clerk"),
            "/api/svc/gateway": _load("services/model-gateway/main.py", "adversa_gateway"),
        }
    return _APPS


def mount_services(app) -> None:
    for prefix, sub in service_apps().items():
        app.mount(prefix, sub)


def local_response(method: str, url: str, json: dict | None = None, headers: dict | None = None, timeout: float = 10):
    """Call a mounted service in-process. Returns None when the URL is not one of them."""
    path = urlparse(url).path
    for prefix, sub in service_apps().items():
        if path != prefix and not path.startswith(prefix + "/"):
            continue
        inner = path[len(prefix):] or "/"
        if not inner.startswith("/"):
            inner = "/" + inner
        client = TestClient(sub)
        return client.request(method, inner, json=json, headers=headers)
