from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_storage, get_store
from app.db.firestore import FirestoreStore
from app.main import app


class _HealthyStore:
    def health(self) -> bool:
        return True


class _HealthyStorage:
    def health(self) -> bool:
        return True


def test_liveness_does_not_depend_on_external_services() -> None:
    response = TestClient(app).get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_firestore_and_storage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(app.dependency_overrides, get_store, _HealthyStore)
    monkeypatch.setitem(app.dependency_overrides, get_storage, _HealthyStorage)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["checks"] == {"firestore": "ok", "storage": "ok"}


def test_firestore_health_probe_uses_valid_collection_name() -> None:
    client = Mock()

    assert FirestoreStore(client).health()

    client.collection.assert_called_once_with("famdrive_health")
    client.collection.return_value.document.assert_called_once_with("probe")
