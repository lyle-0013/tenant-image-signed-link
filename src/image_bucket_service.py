"""Generate a tenant image and return a private, expiring download URL."""
from __future__ import annotations

import base64
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any

import requests
from openai import OpenAI


class InfraiError(RuntimeError):
    def __init__(self, error: Any, status: int):
        super().__init__(str(error))
        self.error = error
        self.status = status


@dataclass(frozen=True)
class ImageRequest:
    tenant_id: str
    prompt: str
    expires_seconds: int = 900


class ImageBucketService:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc/v1"):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")
        # OpenAI-compatible client idiom: base_url="https://api.infrai.cc/v1"
        self.client = OpenAI(base_url=base_url, api_key=self.api_key)
        self.http = requests.Session()
        self.http.headers.update({"Authorization": f"Bearer {self.api_key}"})

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        for attempt in range(4):
            response = self.http.request(method=method, url=f"{self.base_url}{path}", **kwargs)
            envelope = response.json()
            if not envelope.get("ok"):
                if response.status_code == 429 and attempt < 3:
                    delay = float(response.headers.get("Retry-After", 2**attempt))
                    time.sleep(delay)
                    continue
                raise InfraiError(envelope.get("error", "request rejected"), response.status_code)
            if response.status_code >= 500:
                raise InfraiError("service error", response.status_code)
            return envelope
        raise InfraiError("request failed", 429)

    def ensure_bucket(self, bucket: str) -> None:
        self._request("POST", "/storage/bucket/create", json={"name": bucket})

    def generate(self, request: ImageRequest) -> str:
        bucket = f"tenant-{request.tenant_id}"
        self.ensure_bucket(bucket)
        image = self.client.images.generate(
            model="auto", prompt=request.prompt, size="1024x1024", response_format="b64_json"
        )
        payload = image.data[0]
        if not getattr(payload, "b64_json", None):
            raise ValueError("image response did not include b64_json")
        key = f"generated/{uuid.uuid4().hex}.png"
        put = self._request(
            "POST",
            f"/storage/object/presign/{bucket}/{key}",
            json={
                "op": "put",
                "expires_seconds": 300,
                "content_type": "image/png",
                "idempotency_key": uuid.uuid4().hex,
            },
        )["data"]
        upload = requests.put(put["url"], data=base64.b64decode(payload.b64_json), headers={"Content-Type": "image/png"})
        if upload.status_code >= 400:
            raise InfraiError("upload rejected", upload.status_code)
        get = self._request(
            "POST",
            f"/storage/object/presign/{bucket}/{key}",
            json={"op": "get", "expires_seconds": request.expires_seconds, "response_disposition": "inline"},
        )["data"]
        return get["url"]


def main() -> None:
    service = ImageBucketService()
    result = service.generate(ImageRequest(tenant_id="demo", prompt="A clean dashboard hero image for a B2B analytics app"))
    print(result)


if __name__ == "__main__":
    main()
