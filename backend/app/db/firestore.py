"""Firestore-backed document store for application metadata."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Any, TypeVar

import firebase_admin
from firebase_admin import credentials, firestore
from google.api_core.exceptions import AlreadyExists
from sqlalchemy import inspect

from app.config import settings

ModelT = TypeVar("ModelT")
EntityKey = tuple[str, str]


def _firebase_client() -> Any:
    project_id = settings.FIREBASE_PROJECT_ID.strip()
    if not project_id:
        raise RuntimeError("FIREBASE_PROJECT_ID must be configured for Firestore")

    service_account_file = settings.FIREBASE_SERVICE_ACCOUNT_FILE.strip()
    service_account_json = settings.FIREBASE_SERVICE_ACCOUNT_JSON.strip()
    if service_account_file:
        credential = credentials.Certificate(service_account_file)
    elif service_account_json:
        try:
            service_account = json.loads(service_account_json)
        except json.JSONDecodeError as exc:
            raise RuntimeError("FIREBASE_SERVICE_ACCOUNT_JSON is not valid JSON") from exc
        credential = credentials.Certificate(service_account)
    else:
        raise RuntimeError(
            "Configure FIREBASE_SERVICE_ACCOUNT_FILE or FIREBASE_SERVICE_ACCOUNT_JSON"
        )
    credential_project = getattr(credential, "project_id", None)
    if credential_project and credential_project != project_id:
        raise RuntimeError("Firebase service account does not match FIREBASE_PROJECT_ID")

    try:
        app = firebase_admin.get_app()
    except ValueError:
        app = firebase_admin.initialize_app(credential, {"projectId": project_id})
    if app.project_id != project_id:
        raise RuntimeError("Firebase Admin SDK project does not match FIREBASE_PROJECT_ID")
    return firestore.client(app=app)


class FirestoreStore:
    """Small unit-of-work API shared by the existing application services."""

    def __init__(self, client: Any | None = None) -> None:
        self._client = client
        self._pending: dict[EntityKey, Any] = {}
        self._created: set[EntityKey] = set()
        self._deleted: set[EntityKey] = set()
        self._identity_map: dict[EntityKey, Any] = {}
        self._originals: dict[EntityKey, dict[str, Any]] = {}

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = _firebase_client()
        return self._client

    @staticmethod
    def _collection(model: type[Any]) -> str:
        return model.__tablename__

    @staticmethod
    def _key(entity: Any) -> EntityKey:
        return (entity.__tablename__, str(entity.id))

    @staticmethod
    def _assign_defaults(entity: Any) -> None:
        if getattr(entity, "id", None) is None:
            if entity.__tablename__ == "users":
                normalized_email = str(entity.email).strip().lower()
                stable_key = f"famdrive:user:{normalized_email}"
            elif entity.__tablename__ == "family_memberships":
                stable_key = (
                    f"famdrive:membership:{entity.family_id}:{entity.user_id}"
                )
            elif entity.__tablename__ == "invitations":
                stable_key = f"famdrive:invitation:{entity.code}"
            elif entity.__tablename__ in {"password_reset_tokens", "refresh_tokens"}:
                stable_key = f"famdrive:token:{entity.token_hash}"
            elif entity.__tablename__ == "file_permissions":
                stable_key = f"famdrive:file-permission:{entity.file_id}:{entity.user_id}"
            else:
                stable_key = ""
            entity.id = (
                str(uuid.uuid5(uuid.NAMESPACE_URL, stable_key))
                if stable_key
                else str(uuid.uuid4())
            )

        mapper = inspect(type(entity))
        for attribute in mapper.column_attrs:
            if getattr(entity, attribute.key, None) is not None:
                continue
            column_default = attribute.columns[0].default
            if column_default is not None:
                value = column_default.arg
                setattr(
                    entity,
                    attribute.key,
                    value(None) if callable(value) else value,
                )

    @staticmethod
    def _plain_datetime(value: Any) -> Any:
        if isinstance(value, datetime):
            if value.tzinfo is not None:
                value = value.astimezone(timezone.utc).replace(tzinfo=None)
            return datetime(
                value.year,
                value.month,
                value.day,
                value.hour,
                value.minute,
                value.second,
                value.microsecond,
            )
        return value

    @classmethod
    def _to_document(cls, entity: Any) -> dict[str, Any]:
        mapper = inspect(type(entity))
        return {
            attribute.key: cls._plain_datetime(getattr(entity, attribute.key))
            for attribute in mapper.column_attrs
        }

    @classmethod
    def _from_document(cls, model: type[ModelT], document: Any) -> ModelT:
        values = document.to_dict() or {}
        values.setdefault("id", document.id)
        for field, value in values.items():
            values[field] = cls._plain_datetime(value)
        return model(**values)

    def _load_document(self, model: type[ModelT], document: Any) -> ModelT:
        key = (self._collection(model), document.id)
        if key in self._pending:
            return self._pending[key]
        if key not in self._identity_map:
            entity = self._from_document(model, document)
            self._identity_map[key] = entity
            self._originals[key] = self._to_document(entity)
        return self._identity_map[key]

    @staticmethod
    def _matches(entity: Any, filters: Mapping[str, Any]) -> bool:
        return all(getattr(entity, field, None) == value for field, value in filters.items())

    def get(self, model: type[ModelT], entity_id: str | None) -> ModelT | None:
        if entity_id is None:
            return None
        key = (self._collection(model), str(entity_id))
        if key in self._deleted:
            return None
        if key in self._pending:
            return self._pending[key]
        if key in self._identity_map:
            return self._identity_map[key]

        document = self.client.collection(key[0]).document(key[1]).get()
        if not document.exists:
            return None
        return self._load_document(model, document)

    def query(
        self,
        model: type[ModelT],
        filters: Mapping[str, Any] | None = None,
        *,
        order_by: Sequence[tuple[str, bool]] = (),
        offset: int = 0,
        limit: int | None = None,
    ) -> list[ModelT]:
        filters = filters or {}
        collection_name = self._collection(model)
        query = self.client.collection(collection_name)
        if filters:
            from google.cloud.firestore_v1.base_query import FieldFilter

            field, value = next(iter(filters.items()))
            query = query.where(filter=FieldFilter(field, "==", value))

        results = {
            document.id: self._load_document(model, document)
            for document in query.stream()
        }
        for key, entity in self._pending.items():
            if key[0] == collection_name:
                results[key[1]] = entity
        for key in self._deleted:
            if key[0] == collection_name:
                results.pop(key[1], None)

        entities = [
            entity for entity in results.values() if self._matches(entity, filters)
        ]
        for field, descending in reversed(order_by):
            entities.sort(
                key=lambda entity: (
                    getattr(entity, field, None) is None,
                    getattr(entity, field, None),
                ),
                reverse=descending,
            )
        if offset:
            entities = entities[offset:]
        if limit is not None:
            entities = entities[:limit]
        return entities

    def first(
        self,
        model: type[ModelT],
        filters: Mapping[str, Any],
    ) -> ModelT | None:
        if self._collection(model) == "users" and filters.get("email"):
            normalized_email = str(filters["email"]).strip().lower()
            user_id = str(
                uuid.uuid5(uuid.NAMESPACE_URL, f"famdrive:user:{normalized_email}")
            )
            user = self.get(model, user_id)
            if user is not None and self._matches(user, filters):
                return user
        if self._collection(model) == "users" and filters.get("firebase_uid"):
            firebase_uid = str(filters["firebase_uid"])
            for (collection, _), entity in self._pending.items():
                if collection == "users" and entity.firebase_uid == firebase_uid:
                    return entity
            index_id = hashlib.sha256(firebase_uid.encode("utf-8")).hexdigest()
            index = (
                self.client.collection("user_firebase_uids")
                .document(index_id)
                .get()
            )
            if index.exists:
                indexed_user = self.get(model, index.to_dict()["user_id"])
                if indexed_user is not None and self._matches(indexed_user, filters):
                    return indexed_user
        matches = self.query(model, filters, limit=1)
        return matches[0] if matches else None

    def add(self, entity: Any) -> None:
        self._assign_defaults(entity)
        key = self._key(entity)
        if (
            key not in self._pending
            and key not in self._deleted
            and key not in self._identity_map
        ):
            self._created.add(key)
        self._deleted.discard(key)
        self._pending[key] = entity

    def delete(self, entity: Any) -> None:
        key = self._key(entity)
        self._pending.pop(key, None)
        if key in self._created:
            self._created.discard(key)
            return
        self._deleted.add(key)

    def flush(self) -> None:
        return None

    def refresh(self, entity: ModelT) -> ModelT:
        return entity

    def commit(self) -> None:
        writes = dict(self._pending)
        for key, entity in self._identity_map.items():
            if (
                key not in self._deleted
                and key not in writes
                and self._to_document(entity) != self._originals[key]
            ):
                writes[key] = entity
        deletes = list(self._deleted)
        operations: list[tuple[str, EntityKey, Any]] = [
            ("create" if key in self._created else "set", key, entity)
            for key, entity in writes.items()
        ]
        for key, entity in writes.items():
            if key[0] != "users":
                continue
            previous_uid = self._originals.get(key, {}).get("firebase_uid")
            current_uid = entity.firebase_uid
            if previous_uid == current_uid:
                continue
            if previous_uid:
                previous_index_id = hashlib.sha256(
                    previous_uid.encode("utf-8")
                ).hexdigest()
                previous_index = (
                    self.client.collection("user_firebase_uids")
                    .document(previous_index_id)
                    .get()
                )
                if (
                    previous_index.exists
                    and previous_index.to_dict().get("user_id") == entity.id
                ):
                    operations.append(
                        (
                            "delete",
                            ("user_firebase_uids", previous_index_id),
                            None,
                        )
                    )
            if current_uid:
                current_index_id = hashlib.sha256(
                    current_uid.encode("utf-8")
                ).hexdigest()
                current_index = (
                    self.client.collection("user_firebase_uids")
                    .document(current_index_id)
                    .get()
                )
                if current_index.exists:
                    if current_index.to_dict().get("user_id") != entity.id:
                        raise AlreadyExists("Firebase UID is already linked to another user")
                else:
                    operations.append(
                        (
                            "create",
                            ("user_firebase_uids", current_index_id),
                            {"user_id": entity.id},
                        )
                    )
        for key in deletes:
            if key[0] != "users":
                continue
            previous_uid = self._originals.get(key, {}).get("firebase_uid")
            if previous_uid:
                previous_index_id = hashlib.sha256(
                    previous_uid.encode("utf-8")
                ).hexdigest()
                operations.append(
                    (
                        "delete",
                        ("user_firebase_uids", previous_index_id),
                        None,
                    )
                )
        operations.extend(("delete", key, None) for key in deletes)

        for start in range(0, len(operations), 450):
            batch = self.client.batch()
            for operation, key, entity in operations[start : start + 450]:
                document = self.client.collection(key[0]).document(key[1])
                if operation == "create":
                    values = (
                        entity
                        if isinstance(entity, dict)
                        else self._to_document(entity)
                    )
                    batch.create(document, values)
                elif operation == "set":
                    batch.set(document, self._to_document(entity), merge=True)
                else:
                    batch.delete(document)
            batch.commit()

        self._pending.clear()
        self._created.clear()
        self._deleted.clear()
        for key, entity in writes.items():
            self._identity_map[key] = entity
            self._originals[key] = self._to_document(entity)
        for key in deletes:
            self._identity_map.pop(key, None)
            self._originals.pop(key, None)

    def rollback(self) -> None:
        for key, entity in self._identity_map.items():
            original = self._originals[key]
            for field, value in original.items():
                setattr(entity, field, value)
        self._pending.clear()
        self._created.clear()
        self._deleted.clear()

    def health(self) -> bool:
        self.client.collection("famdrive_health").document("probe").get()
        return True


def get_store() -> FirestoreStore:
    return FirestoreStore()
