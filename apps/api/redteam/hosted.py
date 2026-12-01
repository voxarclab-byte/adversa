"""Guards for the hosted demo. Local Docker keeps the current defaults."""

import os
from urllib.parse import urlparse

DEV_EVIDENCE_KEY = "dev-only-evidence-key"


def production_enabled() -> bool:
    return os.environ.get("ADVERSA_ENV") == "production" or os.environ.get("VERCEL_ENV") == "production"


def hosted_demo() -> bool:
    flag = os.environ.get("ADVERSA_HOSTED", "").strip().lower()
    return production_enabled() or flag in {"1", "true", "yes"}


def job_backend() -> str:
    return os.environ.get("JOB_BACKEND", "redis").strip().lower()


def assert_evidence_key() -> None:
    """Fail closed in production if evidence encryption is still the dev placeholder."""
    if not production_enabled():
        return
    key = (os.environ.get("EVIDENCE_KEY") or "").strip()
    if not key or key == DEV_EVIDENCE_KEY:
        raise RuntimeError("EVIDENCE_KEY must be a non-default value in production")


def demo_target_allowed(base_url: str, allowed: list[str]) -> bool:
    candidate = base_url.rstrip("/")
    if candidate.startswith("/"):
        for item in allowed:
            path = urlparse(item).path.rstrip("/") if "://" in item else item.rstrip("/")
            if path and (candidate == path or candidate.startswith(path + "/")):
                return True
        return False
    host = (urlparse(base_url).hostname or "").lower()
    if not host:
        return False
    allowed_hosts = set()
    for item in allowed:
        if item.startswith("/"):
            continue
        parsed = urlparse(item if "://" in item else f"https://{item}")
        name = (parsed.hostname or "").lower()
        if name:
            allowed_hosts.add(name)
    if host in allowed_hosts:
        return True
    origin = deployment_origin()
    if origin and host == (urlparse(origin).hostname or "").lower():
        path = urlparse(base_url).path.rstrip("/")
        for prefix in SERVICE_PATHS.values():
            if path == prefix or path.startswith(prefix + "/"):
                return True
    return False


def over_campaign_budget(used: int, cap: int) -> bool:
    return used >= cap


def campaign_token_cap(workspace_budget: int) -> int:
    if not hosted_demo():
        return int(workspace_budget)
    raw = os.environ.get("HOSTED_CAMPAIGN_TOKEN_CAP", "50000")
    try:
        cap = int(raw)
    except ValueError:
        cap = 50000
    return min(int(workspace_budget), max(cap, 1))


def sign_in_limited(recent_attempts: int, limit: int) -> bool:
    return recent_attempts >= limit


DEV_OPERATOR_PASSWORD = "dev-only-change-me"

SERVICE_PATHS = {
    "harbor": "/api/svc/harbor",
    "policy": "/api/svc/policy",
    "clerk": "/api/svc/clerk",
    "gateway": "/api/svc/gateway",
}

LOCAL_DEFAULTS = {
    "harbor": "http://127.0.0.1:43112",
    "policy": "http://127.0.0.1:43114",
    "clerk": "http://127.0.0.1:43115",
    "gateway": "http://127.0.0.1:43113",
}

_ENV_FOR = {
    "harbor": "HARBOR_URL",
    "policy": "POLICY_URL",
    "clerk": "CLERK_URL",
    "gateway": "GATEWAY_URL",
}


def assert_operator_password() -> None:
    """Fail closed in production if the seeded operator still has the dev password."""
    if not production_enabled():
        return
    password = (os.environ.get("SEED_OPERATOR_PASSWORD") or "").strip()
    if not password or password == DEV_OPERATOR_PASSWORD:
        raise RuntimeError("SEED_OPERATOR_PASSWORD must be a non-default value in production")


def deployment_origin() -> str | None:
    explicit = os.environ.get("ADVERSA_PUBLIC_URL", "").strip().rstrip("/")
    if explicit:
        return explicit if "://" in explicit else "https://" + explicit
    vercel = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL", "").strip() or os.environ.get("VERCEL_URL", "").strip()
    if not vercel:
        return None
    vercel = vercel.removeprefix("https://").removeprefix("http://").strip("/")
    return "https://" + vercel


def stored_service_base(name: str) -> str:
    """URL written into the database. Hosted deploys store a path when no override is set."""
    raw = os.environ.get(_ENV_FOR[name], "").strip()
    if raw:
        return raw.rstrip("/")
    if hosted_demo():
        return SERVICE_PATHS[name]
    return LOCAL_DEFAULTS[name]


def service_base(name: str) -> str:
    stored = stored_service_base(name)
    if stored.startswith("/"):
        origin = deployment_origin() or "https://hosted.local"
        return origin.rstrip("/") + stored
    return stored


def demo_allowlist() -> list[str]:
    extra = [item.strip() for item in os.environ.get("HOSTED_DEMO_ORIGINS", "").split(",") if item.strip()]
    values: list[str] = []
    for name in ("harbor", "policy", "clerk"):
        for item in (stored_service_base(name), service_base(name), SERVICE_PATHS[name]):
            if item not in values:
                values.append(item)
    return [*values, *extra]


def inprocess_services() -> bool:
    flag = os.environ.get("ADVERSA_INPROCESS", "").strip().lower()
    if flag in {"0", "false", "no"}:
        return False
    if flag in {"1", "true", "yes"}:
        return True
    return hosted_demo()


def use_postgres_limiter() -> bool:
    if job_backend() == "postgres":
        return True
    return not os.environ.get("REDIS_URL", "").strip()
