from __future__ import annotations

from datetime import datetime, timezone

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import models
from app.config import settings
from app.core import security
from app.db.base import Base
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


def test_firebase_session_creates_and_reuses_local_user(firebase_key: object) -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as db:
            claims = security.verify_firebase_id_token(
                _firebase_token(firebase_key)
            )
            first_user, first_tokens = firebase_session(db, claims)
            second_user, second_tokens = firebase_session(db, claims)

            assert first_user.id == second_user.id
            assert first_user.firebase_uid == "firebase-user-123"
            assert first_user.password_hash is None
            assert first_user.status == "pending"
            assert first_tokens["access_token"] != second_tokens["access_token"]
            assert len(db.scalars(select(User)).all()) == 1
            assert len(db.scalars(select(FamilyMembership)).all()) == 1
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
