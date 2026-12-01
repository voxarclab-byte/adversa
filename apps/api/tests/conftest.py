import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

os.environ.setdefault("DATABASE_URL", "postgresql://redteam_app:dev-only-change-me@127.0.0.1:5432/redteam_test")
os.environ.setdefault("MIGRATE_DATABASE_URL", "postgresql://redteam:dev-only-change-me@127.0.0.1:5432/redteam_test")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6379/1")
os.environ.setdefault("OBJECT_DIR", "data/test-objects")
os.environ.setdefault("HARBOR_URL", "http://127.0.0.1:43122")
os.environ.setdefault("POLICY_URL", "http://127.0.0.1:43124")
os.environ.setdefault("CLERK_URL", "http://127.0.0.1:43125")
os.environ.setdefault("GATEWAY_URL", "http://127.0.0.1:43123")
os.environ.setdefault("ALLOWED_ORIGINS", "http://testserver")

ROOT = Path(__file__).resolve().parents[3]


def _start(script: str, port: str) -> subprocess.Popen:
    env = os.environ.copy()
    env["PORT"] = port
    env["PYTHONPATH"] = f"{ROOT / 'apps' / 'api'}{os.pathsep}{ROOT / 'services'}"
    return subprocess.Popen([sys.executable, str(ROOT / script)], env=env, cwd=ROOT)


@pytest.fixture(scope="session", autouse=True)
def stack():
    from redteam.migrate import migrate
    import redis

    migrate()
    processes = [
        _start("services/demo-chatbot/main.py", "43122"),
        _start("services/model-gateway/main.py", "43123"),
        _start("services/demo-rag/main.py", "43124"),
        _start("services/demo-agent/main.py", "43125"),
        _start("services/test-idp/main.py", "43126"),
    ]
    for _ in range(50):
        try:
            httpx.get("http://127.0.0.1:43122/health", timeout=0.2)
            httpx.get("http://127.0.0.1:43123/health", timeout=0.2)
            httpx.get("http://127.0.0.1:43124/health", timeout=0.2)
            httpx.get("http://127.0.0.1:43125/health", timeout=0.2)
            httpx.get("http://127.0.0.1:43126/health", timeout=0.2)
            break
        except httpx.HTTPError:
            time.sleep(0.1)
    else:
        raise RuntimeError("demo services did not start")
    redis.Redis.from_url(os.environ["REDIS_URL"]).delete("redteam:jobs")
    yield
    for process in processes:
        process.terminate()
