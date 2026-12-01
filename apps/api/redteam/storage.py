import hashlib
import json
import os
from pathlib import Path
from urllib.parse import quote

from redteam.settings import get_settings


def object_backend() -> str:
    return os.environ.get("OBJECT_STORE", "filesystem").strip().lower()


def put_text(key: str, text: str, sensitive: bool = False) -> str:
    from redteam.enterprise import encrypt_text

    stored = encrypt_text(text) if sensitive else text
    data = stored.encode()
    backend = object_backend()
    if backend == "supabase":
        _put_http(_supabase_request(key), data)
    elif backend == "vercel-blob":
        _put_http(_blob_request(key), data)
    else:
        settings = get_settings()
        path = Path(settings.object_dir) / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return hashlib.sha256(text.encode()).hexdigest()


def get_text(key: str) -> str:
    from redteam.enterprise import decrypt_text

    backend = object_backend()
    if backend == "supabase":
        raw = _get_http(_supabase_request(key, method="GET"))
    elif backend == "vercel-blob":
        listing = json.loads(_get_http(blob_lookup_request(key)))
        raw = _get_http(blob_content_request(blob_url_for_key(key, listing)))
    else:
        settings = get_settings()
        raw = (Path(settings.object_dir) / key).read_text()
    return decrypt_text(raw)


def _supabase_request(key: str, method: str = "POST") -> dict:
    base = os.environ["SUPABASE_URL"].rstrip("/")
    bucket = os.environ.get("SUPABASE_STORAGE_BUCKET", "adversa-evidence")
    token = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    return {
        "method": method,
        "url": f"{base}/storage/v1/object/{bucket}/{key}",
        "headers": {"Authorization": f"Bearer {token}", "Content-Type": "text/plain"},
    }


def _blob_request(key: str, method: str = "PUT") -> dict:
    """Upload. Reads do not use this URL. Vercel Blob's pathname route does not return bytes."""
    return {
        "method": method,
        "url": "https://vercel.com/api/blob?pathname=" + quote(key, safe="/"),
        "headers": {
            "Authorization": f"Bearer {_blob_token()}",
            "x-content-type": "text/plain",
            "x-api-version": "11",
            "x-vercel-blob-access": "private",
            "x-add-random-suffix": "0",
            "x-allow-overwrite": "1",
        },
    }


def _blob_token() -> str:
    return os.environ["BLOB_READ_WRITE_TOKEN"]


def blob_lookup_request(key: str) -> dict:
    """List or head the pathname so a private store can return its blob URL."""
    return {
        "method": "GET",
        "url": "https://vercel.com/api/blob?prefix=" + quote(key, safe=""),
        "headers": {"Authorization": f"Bearer {_blob_token()}"},
    }


def blob_url_for_key(key: str, listing: dict) -> str:
    for blob in listing.get("blobs") or []:
        pathname = blob.get("pathname") or ""
        if blob.get("url") and (pathname == key or pathname.startswith(key)):
            return blob["url"]
    if listing.get("url"):
        return listing["url"]
    raise FileNotFoundError(key)


def blob_content_request(blob_url: str) -> dict:
    return {
        "method": "GET",
        "url": blob_url,
        "headers": {"Authorization": f"Bearer {_blob_token()}"},
    }


def _put_http(spec: dict, data: bytes, transport=None) -> None:
    import httpx

    sender = transport or httpx.request
    response = sender(spec["method"], spec["url"], headers=spec["headers"], content=data, timeout=30)
    response.raise_for_status()


def _get_http(spec: dict, transport=None) -> str:
    import httpx

    sender = transport or httpx.request
    response = sender(spec["method"], spec["url"], headers=spec["headers"], timeout=30)
    response.raise_for_status()
    return response.text
