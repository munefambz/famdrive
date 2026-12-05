from datetime import datetime
from unittest.mock import Mock

from app.db.firestore import FirestoreStore
from app.models.storage import Folder
from app.models.user import User
from app.schemas.folder import Breadcrumb
from app.services.folders import folder_to_response
from app.services.usage import user_response


def test_user_response_enriches_storage_values() -> None:
    db = Mock(spec=FirestoreStore)
    db.query.return_value = []
    user = User(
        id="user-id",
        full_name="FamDrive User",
        email="member@example.com",
        role="member",
        status="active",
        storage_limit_bytes=1024,
        created_at=datetime(2026, 1, 1),
    )

    response = user_response(user, db)

    assert response.storage_used_bytes == 0
    assert response.storage_limit_bytes == 1024


def test_user_response_treats_legacy_5gb_and_zero_as_unlimited() -> None:
    db = Mock(spec=FirestoreStore)
    db.query.return_value = []
    for raw_limit in (0, 5 * 1024**3):
        user = User(
            id="user-id",
            full_name="FamDrive User",
            email="member@example.com",
            role="member",
            status="active",
            storage_limit_bytes=raw_limit,
            created_at=datetime(2026, 1, 1),
        )
        response = user_response(user, db)
        assert response.storage_limit_bytes == 0


def test_folder_response_includes_breadcrumbs() -> None:
    db = Mock(spec=FirestoreStore)
    folder = Folder(
        id="folder-id",
        name="Documents",
        owner_id="user-id",
        scope="private",
        created_at=datetime(2026, 1, 1),
        updated_at=datetime(2026, 1, 1),
    )

    response = folder_to_response(db, folder)

    assert response.breadcrumbs == [Breadcrumb(id="folder-id", name="Documents")]
