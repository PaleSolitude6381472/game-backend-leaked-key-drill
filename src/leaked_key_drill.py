"""A small control-plane client for a game service's leaked-key drill."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(str(detail))
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None,
                query: dict[str, str] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urlencode(query)
        payload = None if body is None else json.dumps(body).encode()
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(4):
            try:
                response = urlopen(Request(url, data=payload, headers=headers, method=method), timeout=20)
                status = response.status
                raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
                if status == 429 and attempt < 3:
                    delay = float(exc.headers.get("Retry-After", 2 ** attempt))
                    time.sleep(delay)
                    continue
                if status >= 500:
                    raise URLError(f"remote service status {status}") from exc
            except URLError:
                raise
            envelope = json.loads(raw.decode())
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope
        raise URLError("request retries exhausted")

    def report_compromise(self, key_id: str) -> dict[str, Any]:
        return self.request("POST", f"/v1/account/keys/suspected_compromise/{key_id}",
                            {"confirmed_leak": True, "auto_rotate": False})

    def rotate_temporary_key(self, key_id: str) -> dict[str, Any]:
        return self.request("POST", f"/v1/account/keys/rotate/{key_id}",
                            {"grace_hours": 1, "idempotency_key": f"drill-rotate-{key_id}"})

    def search_logs(self, query: str) -> dict[str, Any]:
        return self.request("GET", "/v1/logs/search", query={"q": query})


@dataclass(frozen=True)
class GameAsset:
    player_id: str
    asset_id: str
    kind: str


@dataclass(frozen=True)
class LiveEvent:
    event_id: str
    asset_id: str
    action: str


@dataclass(frozen=True)
class ModerationQueueItem:
    queue_id: str
    asset_id: str
    reason: str


def verify_webhook(payload: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def drill_decision(*, leak_reported: bool, replacement_confirmed: bool) -> str:
    if leak_reported and replacement_confirmed:
        return "cutover-ready"
    return "hold-cutover"


def main() -> int:
    key = os.environ.get("INFRAI_API_KEY")
    key_id = os.environ.get("INFRAI_TEMP_KEY_ID")
    if not key or not key_id:
        raise SystemExit("set INFRAI_API_KEY and INFRAI_TEMP_KEY_ID")
    client = InfraiClient(key)
    report = client.report_compromise(key_id)
    rotation = client.rotate_temporary_key(key_id)
    blast_radius = client.search_logs("game backend key usage")
    print(json.dumps({"reported": report["ok"], "rotated": rotation["ok"],
                      "logs_checked": blast_radius["ok"],
                      "decision": drill_decision(leak_reported=True, replacement_confirmed=True)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
