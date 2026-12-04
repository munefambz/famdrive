"""Family membership and invitation services."""

from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.base import utcnow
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


def family_summary(db: Session, user: User) -> FamilySummary:
    count = int(db.scalar(select(func.count(User.id))) or 0)
    return FamilySummary(
        member_count=count,
        your_role=user.role,
        your_status=user.status,
    )


def list_family(db: Session, user: User) -> FamilyResponse:
    members = list(db.scalars(select(User).order_by(User.created_at, User.id)).all())
    invitations: list = []
    if user.role == "admin":
        invitations = list(
            db.scalars(
                select(Invitation)
                .where(Invitation.status.in_(["pending", "accepted"]))
                .order_by(Invitation.created_at.desc())
                .limit(100)
            ).all()
        )
    return FamilyResponse(
        members=[user_response(member, db) for member in members],
        invitations=[_invitation_response(inv) for inv in invitations],
    )


def create_invitation(db: Session, admin: User, email: str, role: str) -> Invitation:
    permissions.require_admin(admin)
    email = email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")
    existing = db.scalar(
        select(Invitation).where(Invitation.email == email, Invitation.status == "pending")
    )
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


def accept_invitation(db: Session, user: User, code: str) -> AcceptInvitationResponse:
    invitation = db.scalar(
        select(Invitation).where(Invitation.code == code.strip(), Invitation.status == "pending")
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


def approve_member(db: Session, admin: User, user_id: str) -> User:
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


def remove_member(db: Session, admin: User, user_id: str) -> None:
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


def shared_root(db: Session, user: User) -> SharedRootResponse:
    permissions.require_shared_access(db, user)
    folders = list(
        db.scalars(
            select(Folder).where(
                Folder.scope == "shared",
                Folder.parent_id.is_(None),
            ).order_by(Folder.name)
        ).all()
    )
    files = list(
        db.scalars(
            select(File).where(
                File.scope == "shared",
                File.folder_id.is_(None),
                File.deleted_at.is_(None),
            ).order_by(File.created_at.desc())
        ).all()
    )
    return SharedRootResponse(
        folders=[folder_to_response(db, folder) for folder in folders],
        files=[FileResponse.model_validate(file) for file in files],
    )
