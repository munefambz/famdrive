from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from google.api_core.exceptions import AlreadyExists

from app import models
from app.config import settings
from app.core import security
from app.db.firestore import FirestoreStore
from app.models.user import FamilyMembership, User
from app.services.auth import firebase_session

PROJECT_ID = "famdrive-test"


class _FakeSigningKey:
    def __init__(self, key: object) -> None:
        self.key = key


class _FakeJwkClient:
    def __init__(self, key: object) -> None:
        self._key = key

    def get_signing_key_from_jwt(self, token: str) -> _FakeSigningKey:
        return _FakeSigningKey(self._key)


class _FakeSnapshot:
    def __init__(self, document_id: str, values: dict[str, object] | None) -> None:
        self.id = document_id
        self._values = values
        self.exists = values is not None

    def to_dict(self) -> dict[str, object] | None:
        return self._values


class _FakeDocumentReference:
    def __init__(self, client: "_FakeFirestoreClient", collection: str, document_id: str) -> None:
        self.client = client
        self.collection = collection
        self.id = document_id

    def get(self) -> _FakeSnapshot:
        values = self.client.documents.get(self.collection, {}).get(self.id)
        return _FakeSnapshot(self.id, values)


class _FakeQuery:
    def __init__(
        self,
        client: "_FakeFirestoreClient",
        collection: str,
        filters: tuple[tuple[str, str, object], ...] = (),
    ) -> None:
        self.client = client
        self.collection = collection
        self.filters = filters

    def where(self, *, filter: Any) -> "_FakeQuery":
        return _FakeQuery(
            self.client,
            self.collection,
            self.filters + ((filter.field_path, filter.op_string, filter.value),),
        )

    def stream(self) -> list[_FakeSnapshot]:
        documents = self.client.documents.get(self.collection, {})
        return [
            _FakeSnapshot(document_id, values)
            for document_id, values in documents.items()
            if all(
                operation == "==" and values.get(field) == expected
                for field, operation, expected in self.filters
            )
        ]


class _FakeCollection(_FakeQuery):
    def document(self, document_id: str) -> _FakeDocumentReference:
        return _FakeDocumentReference(self.client, self.collection, document_id)


class _FakeBatch:
    def __init__(self, client: "_FakeFirestoreClient") -> None:
        self.client = client
        self.operations: list[tuple[str, _FakeDocumentReference, dict[str, object] | None]] = []

    def create(self, reference: _FakeDocumentReference, values: dict[str, object]) -> None:
        self.operations.append(("create", reference, values))

    def set(
        self,
        reference: _FakeDocumentReference,
        values: dict[str, object],
        *,
        merge: bool = False,
    ) -> None:
        self.operations.append(("set", reference, values))

    def delete(self, reference: _FakeDocumentReference) -> None:
        self.operations.append(("delete", reference, None))

    def commit(self) -> None:
        for operation, reference, _ in self.operations:
            if operation == "create" and reference.get().exists:
                raise AlreadyExists("Document already exists")
        for operation, reference, values in self.operations:
            collection = self.client.documents.setdefault(reference.collection, {})
            if operation == "delete":
                collection.pop(reference.id, None)
            else:
                collection[reference.id] = values or {}


class _FakeFirestoreClient:
    def __init__(self) -> None:
        self.documents: dict[str, dict[str, dict[str, object]]] = {}

    def collection(self, name: str) -> _FakeCollection:
        return _FakeCollection(self, name)

    def batch(self) -> _FakeBatch:
        return _FakeBatch(self)


@pytest.fixture
def firebase_key(monkeypatch: pytest.MonkeyPatch) -> object:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(security, "_firebase_jwks", _FakeJwkClient(private_key.public_key()))
    monkeypatch.setattr(settings, "FIREBASE_PROJECT_ID", PROJECT_ID)
    return private_key


def _firebase_token(private_key: object, *, audience: str = PROJECT_ID) -> str:
    now = datetime.now(timezone.utc)
    now_timestamp = int(now.timestamp())
    return jwt.encode(
        {
            "sub": "firebase-user-123",
            "aud": audience,
            "iss": f"https://securetoken.google.com/{PROJECT_ID}",
            "iat": now_timestamp,
            "exp": now_timestamp + 300,
            "auth_time": now_timestamp,
            "email": "member@example.com",
            "email_verified": True,
            "name": "Fam Drive User",
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )


def test_firebase_id_token_requires_project_audience(firebase_key: object) -> None:
    token = _firebase_token(firebase_key, audience="other-project")

    with pytest.raises(HTTPException) as error:
        security.verify_firebase_id_token(token)

    assert error.value.status_code == 401


def test_firebase_id_token_requires_project_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "FIREBASE_PROJECT_ID", "")

    with pytest.raises(HTTPException) as error:
        security.verify_firebase_id_token("not-a-token")

    assert error.value.status_code == 503


def test_firebase_session_creates_and_reuses_firestore_user(firebase_key: object) -> None:
    db = FirestoreStore(_FakeFirestoreClient())
    claims = security.verify_firebase_id_token(_firebase_token(firebase_key))

    first_user, first_tokens = firebase_session(db, claims)
    second_user, second_tokens = firebase_session(db, claims)

    assert first_user.id == second_user.id
    assert first_user.firebase_uid == "firebase-user-123"
    assert first_user.password_hash is None
    assert first_user.status == "pending"
    assert first_tokens["access_token"] != second_tokens["access_token"]
    assert len(db.query(User)) == 1
    assert len(db.query(FamilyMembership)) == 1


def test_firestore_store_rejects_duplicate_user_email() -> None:
    client = _FakeFirestoreClient()
    db = FirestoreStore(client)
    db.add(User(full_name="First", email="member@example.com"))
    db.commit()

    concurrent_request = FirestoreStore(client)
    concurrent_request.add(User(full_name="Second", email="member@example.com"))
    with pytest.raises(AlreadyExists):
        concurrent_request.commit()


def test_firestore_store_rejects_duplicate_firebase_uid() -> None:
    client = _FakeFirestoreClient()
    first_request = FirestoreStore(client)
    first_request.add(
        User(
            full_name="First",
            email="first@example.com",
            firebase_uid="same-firebase-uid",
        )
    )
    first_request.commit()

    second_request = FirestoreStore(client)
    second_request.add(
        User(
            full_name="Second",
            email="second@example.com",
            firebase_uid="same-firebase-uid",
        )
    )
    with pytest.raises(AlreadyExists):
        second_request.commit()


def test_firestore_store_persists_loaded_entity_updates() -> None:
    client = _FakeFirestoreClient()
    creator = FirestoreStore(client)
    creator.add(User(full_name="Member", email="member@example.com"))
    creator.commit()

    updater = FirestoreStore(client)
    user = updater.first(User, {"email": "member@example.com"})
    assert user is not None
    user.status = "active"
    updater.commit()

    refreshed_user = FirestoreStore(client).get(User, user.id)
    assert refreshed_user is not None
    assert refreshed_user.status == "active"


def test_firestore_store_normalizes_firestore_timestamps() -> None:
    snapshot = _FakeSnapshot(
        "user-id",
        {
            "id": "user-id",
            "full_name": "Member",
            "email": "member@example.com",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        },
    )

    user = FirestoreStore._from_document(User, snapshot)

    assert user.created_at.tzinfo is None
    assert user.updated_at.tzinfo is None
