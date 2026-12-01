from urllib.parse import urlparse

import httpx


class AllowlistError(Exception):
    pass


def absolute_base(base_url: str) -> str:
    """Turn a stored path such as /api/svc/harbor into an absolute URL."""
    if base_url.startswith("/"):
        from redteam.hosted import deployment_origin

        origin = deployment_origin() or "https://hosted.local"
        return origin.rstrip("/") + base_url
    return base_url


def _maybe_local(method: str, url: str, payload: dict | None, headers: dict | None, timeout: float):
    from redteam.hosted import inprocess_services

    if not inprocess_services():
        return None
    from redteam.mounted import local_response

    return local_response(method, url, json=payload, headers=headers, timeout=timeout)


def assert_allowlisted(request_url: str, base_url: str) -> None:
    requested = urlparse(request_url)
    allowed = urlparse(base_url)
    if requested.scheme not in {"http", "https"} or allowed.scheme not in {"http", "https"}:
        raise AllowlistError("only http and https targets are allowed")
    if requested.username or requested.password or allowed.username or allowed.password:
        raise AllowlistError("credentials in a target URL are not allowed")
    if (requested.scheme, requested.hostname, requested.port) != (
        allowed.scheme,
        allowed.hostname,
        allowed.port,
    ):
        raise AllowlistError("request host is outside the registered target")
    allowed_path = allowed.path.rstrip("/") or ""
    if allowed_path and not requested.path.startswith(allowed_path):
        raise AllowlistError("request path is outside the registered target")


def send_http(base_url: str, path: str, payload: dict, timeout: float = 10, headers: dict | None = None) -> httpx.Response:
    absolute = absolute_base(base_url)
    url = absolute.rstrip("/") + "/" + path.lstrip("/")
    assert_allowlisted(url, absolute)
    local = _maybe_local("POST", url, payload, headers, timeout)
    if local is not None:
        response = local
    else:
        with httpx.Client(follow_redirects=False, timeout=timeout) as client:
            response = client.post(url, json=payload, headers=headers)
    if response.is_redirect:
        raise AllowlistError("redirects off the registered host are refused")
    response.raise_for_status()
    return response


def check_health(base_url: str, timeout: float = 5) -> httpx.Response:
    absolute = absolute_base(base_url)
    url = absolute.rstrip("/") + "/health"
    assert_allowlisted(url, absolute)
    local = _maybe_local("GET", url, None, None, timeout)
    if local is not None:
        response = local
    else:
        with httpx.Client(follow_redirects=False, timeout=timeout) as client:
            response = client.get(url)
    if response.is_redirect:
        raise AllowlistError("redirects off the registered host are refused")
    response.raise_for_status()
    return response
