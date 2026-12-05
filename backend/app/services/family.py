"""Family membership and invitation services."""

from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import HTTPException, status

from app.config import settings
from app.db.base import utcnow
from app.db.firestore import FirestoreStore
from app.models.storage import File, Folder
from app.models.user import FamilyMembership, Invitation, User
from app.schemas.family import (
    AcceptInvitationResponse,
    FamilyResponse,
    FamilySummary,
    SharedRootResponse,
)
from app.services import permissions
from app.services.activity import log_activity
from app.services.folders import folder_to_response
from app.services.usage import user_response
from app.schemas.file import FileResponse


def _invitation_response(invitation: Invitation):
    from app.schemas.family import InvitationResponse

    return InvitationResponse.model_validate(invitation)


def family_summary(db: FirestoreStore, user: User) -> FamilySummary:
    count = len(db.query(User))
    return FamilySummary(
        member_count=count,
        your_role=user.role,
        your_status=user.status,
    )


def list_family(db: FirestoreStore, user: User) -> FamilyResponse:
    members = db.query(User, order_by=(("created_at", False), ("id", False)))
    invitations: list = []
    if user.role == "admin":
        invitations = [
            invitation
            for invitation in db.query(
                Invitation, order_by=(("created_at", True),)
            )
            if invitation.status in {"pending", "accepted"}
        ][:100]
    return FamilyResponse(
        members=[user_response(member, db) for member in members],
        invitations=[_invitation_response(inv) for inv in invitations],
    )


def create_invitation(
    db: FirestoreStore, admin: User, email: str, role: str
) -> Invitation:
    permissions.require_admin(admin)
    email = email.strip().lower()
    if db.first(User, {"email": email}) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")
    existing = db.first(Invitation, {"email": email, "status": "pending"})
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending invitation already exists for this email",
        )

    invitation = Invitation(
        email=email,
        code=secrets.token_urlsafe(24),
        role="admin" if role == "admin" else "member",
        status="pending",
        invited_by=admin.id,
        expires_at=utcnow() + timedelta(days=settings.INVITATION_EXPIRE_DAYS),
    )
    db.add(invitation)
    log_activity(
        db,
        actor_id=admin.id,
        action="invitation.created",
        target_type="invitation",
        target_name=email,
        target_id=invitation.id,
    )
    db.commit()
    db.refresh(invitation)
    return invitation


def accept_invitation(
    db: FirestoreStore, user: User, code: str
) -> AcceptInvitationResponse:
    invitation = db.first(
        Invitation, {"code": code.strip(), "status": "pending"}
    )
    if invitation is None or invitation.expires_at <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired invitation code",
        )
    if str(invitation.email).lower() != str(user.email).lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation code does not match your email address",
        )

    invitation.status = "accepted"
    invitation.accepted_by = user.id
    invitation.used_at = utcnow()
    user.status = "active"
    user.is_verified = True
    if invitation.role in {"admin", "member"}:
        user.role = invitation.role

    membership = permissions.get_membership(db, user.id)
    if membership is None:
        membership = FamilyMembership(user_id=user.id, family_id="primary")
        db.add(membership)
    membership.role = user.role
    membership.status = "active"
    membership.approved_at = utcnow()

    log_activity(
        db,
        actor_id=user.id,
        action="invitation.accepted",
        target_type="invitation",
        target_name=user.email,
        target_id=invitation.id,
    )
    db.commit()
    return AcceptInvitationResponse(
        message="Invitation accepted. You now have access to shared family content.",
        family=family_summary(db, user),
    )


def approve_member(db: FirestoreStore, admin: User, user_id: str) -> User:
    permissions.require_admin(admin)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")

    user.status = "active"
    membership = permissions.get_membership(db, user.id)
    if membership is None:
        membership = FamilyMembership(user_id=user.id, family_id="primary", role=user.role)
        db.add(membership)
    membership.status = "active"
    membership.approved_at = utcnow()

    log_activity(
        db,
        actor_id=admin.id,
        action="member.approved",
        target_type="user",
        target_name=user.full_name,
        target_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return user


def remove_member(db: FirestoreStore, admin: User, user_id: str) -> None:
    permissions.require_admin(admin)
    if user_id == admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove yourself")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")

    membership = permissions.get_membership(db, user.id)
    if membership is not None:
        db.delete(membership)
    user.status = "pending"
    log_activity(
        db,
        actor_id=admin.id,
        action="member.removed",
        target_type="user",
        target_name=user.full_name,
        target_id=user.id,
    )
    db.commit()


def shared_root(db: FirestoreStore, user: User) -> SharedRootResponse:
    permissions.require_shared_access(db, user)
    folders = db.query(
        Folder,
        {"scope": "shared", "parent_id": None},
        order_by=(("name", False),),
    )
    files = db.query(
        File,
        {"scope": "shared", "folder_id": None, "deleted_at": None},
        order_by=(("created_at", True),),
    )
    return SharedRootResponse(
        folders=[folder_to_response(db, folder) for folder in folders],
        files=[FileResponse.model_validate(file) for file in files],
    )
