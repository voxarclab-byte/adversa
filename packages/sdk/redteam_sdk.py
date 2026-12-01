import httpx


class RedTeamClient:
    def __init__(self, base_url: str, token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self) -> dict:
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def login(self, email: str, password: str) -> dict:
        response = httpx.post(
            f"{self.base_url}/api/v1/session",
            json={"email": email, "password": password},
            timeout=30,
        )
        response.raise_for_status()
        body = response.json()
        self.token = body["token"]
        return body

    def register_target(self, name: str, base_url: str, attestation: str, kind: str = "chatbot") -> dict:
        response = httpx.post(
            f"{self.base_url}/api/v1/targets",
            headers=self._headers(),
            json={
                "name": name,
                "kind": kind,
                "base_url": base_url,
                "attestation": attestation,
                "connector": "http",
            },
            timeout=30,
        )
        response.raise_for_status()
        return response.json()

    def run_test(self, target_id: str, idempotency_key: str) -> dict:
        response = httpx.post(
            f"{self.base_url}/api/v1/targets/{target_id}/tests",
            headers={**self._headers(), "Idempotency-Key": idempotency_key},
            json={},
            timeout=30,
        )
        response.raise_for_status()
        return response.json()
