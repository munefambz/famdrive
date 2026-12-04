"""Family membership, invitations and shared-root endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbDep
from app.schemas.family import (
    AcceptInvitationRequest,
    AcceptInvitationResponse,
    FamilyResponse,
    InvitationCreateRequest,
    InvitationResponse,
    SharedRootResponse,
)
from app.schemas.folder import FolderCreateRequest, FolderResponse
from app.schemas.user import UserResponse
from app.services import family as family_service
from app.services import folders as folder_service
from app.services.usage import user_response

router = APIRouter(prefix="/api/family", tags=["family"])


@router.get("", response_model=FamilyResponse)
def get_family(user: CurrentUser, db: DbDep) -> FamilyResponse:
    return family_service.list_family(db, user)


@router.post(
    "/invitations", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED
)
def create_invitation(
    payload: InvitationCreateRequest, user: CurrentUser, db: DbDep
) -> InvitationResponse:
    invitation = family_service.create_invitation(db, user, payload.email, payload.role)
    return InvitationResponse.model_validate(invitation)


@router.post("/invitations/accept", response_model=AcceptInvitationResponse)
def accept_invitation(
    payload: AcceptInvitationRequest, user: CurrentUser, db: DbDep
) -> AcceptInvitationResponse:
    return family_service.accept_invitation(db, user, payload.code)


@router.post("/members/{user_id}/approve", response_model=UserResponse)
def approve_member(user_id: str, user: CurrentUser, db: DbDep) -> UserResponse:
    member = family_service.approve_member(db, user, user_id)
    return user_response(member, db)


@router.delete("/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(user_id: str, user: CurrentUser, db: DbDep) -> Response:
    family_service.remove_member(db, user, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/shared", response_model=SharedRootResponse)
def shared_root(user: CurrentUser, db: DbDep) -> SharedRootResponse:
    return family_service.shared_root(db, user)


@router.post(
    "/shared", response_model=FolderResponse, status_code=status.HTTP_201_CREATED
)
def create_shared_folder(
    payload: FolderCreateRequest, user: CurrentUser, db: DbDep
) -> FolderResponse:
    folder = folder_service.create_folder(
        db,
        user,
        name=payload.name,
        parent_id=payload.parent_id,
        scope="shared",
    )
    return folder_service.folder_to_response(db, folder)
