import io

import httpx

from app.config import settings
from app.storage.base import safe_key
from app.storage.http import HttpStorageBackend


def test_http_storage_backend_round_trip(monkeypatch) -> None:
    store: dict[str, bytes] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Bearer test-token"
        key = request.url.params["key"]
        if request.method == "PUT":
            store[key] = request.read()
            return httpx.Response(201, json={"bytes": len(store[key])})
        if request.method == "HEAD":
            if key not in store:
                return httpx.Response(404)
            return httpx.Response(200, headers={"Content-Length": str(len(store[key]))})
        if request.method == "GET":
            if key not in store:
                return httpx.Response(404)
            return httpx.Response(200, content=store[key])
        if request.method == "DELETE":
            store.pop(key, None)
            return httpx.Response(200, json={"deleted": True})
        return httpx.Response(405)

    transport = httpx.MockTransport(handler)
    real_client = httpx.Client

    def mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", mock_client)
    monkeypatch.setattr(settings, "HTTP_STORAGE_URL", "https://example.com/famdrive_storage.php")
    monkeypatch.setattr(settings, "HTTP_STORAGE_TOKEN", "test-token")

    backend = HttpStorageBackend()
    key = safe_key("private", "00000000-0000-0000-0000-000000000001", "image", "photo.jpg")

    assert backend.put_stream(io.BytesIO(b"hello-http"), key, "image/jpeg") == 10
    assert backend.exists(key) is True
    assert backend.size(key) == 10
    with backend.open(key) as stream:
        assert stream.read() == b"hello-http"
    backend.delete(key)
    assert backend.exists(key) is False
