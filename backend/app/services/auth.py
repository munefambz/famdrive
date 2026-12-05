"""Registration, login, token rotation and password resets."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import HTTPException, status
from google.api_core.exceptions import AlreadyExists

from app.config import settings
from app.core.security import (
    create_token,
    decode_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.db.base import utcnow
from app.db.firestore import FirestoreStore
from app.models.user import (
    FamilyMembership,
    Invitation,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services import email as email_service
from app.services.activity import log_activity


def _find_invitation(
    db: FirestoreStore,
    email: str,
    invitation_code: str | None,
) -> Invitation | None:
    code = invitation_code.strip() if invitation_code else ""
    if not code:
        return None
    invitation = db.first(Invitation, {"code": code, "status": "pending"})
    if invitation is None or invitation.expires_at <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired invitation code",
        )
    if str(invitation.email).lower() != email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation code does not match this email address",
        )
    return invitation


def _accept_invitation(invitation: Invitation | None, user: User) -> None:
    if invitation is None:
        return
    invitation.status = "accepted"
    invitation.accepted_by = user.id
    invitation.used_at = utcnow()


def issue_token_pair(db: FirestoreStore, user: User) -> dict[str, str]:
    """Issue an access JWT plus an opaque refresh token; store only its hash."""
    access = create_token(user.id, "access")
    refresh = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            expires_at=utcnow() + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.flush()
    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer"}


def register_user(
    db: FirestoreStore, payload: RegisterRequest
) -> tuple[User, dict[str, str]]:
    email = str(payload.email).strip().lower()
    if db.first(User, {"email": email}) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    invitation = _find_invitation(db, email, payload.invitation_code)

    invited = invitation is not None
    status_value = "active" if invited else "pending"
    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=(invitation.role if invitation and invitation.role in {"admin", "member"} else "member"),
        status=status_value,
        is_verified=invited or not settings.EMAIL_VERIFICATION_REQUIRED,
        storage_limit_bytes=settings.USER_STORAGE_LIMIT_BYTES,
    )
    db.add(user)
    db.flush()

    db.add(
        FamilyMembership(
            user_id=user.id,
            family_id="primary",
            role=user.role,
            status="active" if invited else "pending",
            invited_by=invitation.invited_by if invitation else None,
            approved_at=utcnow() if invited else None,
        )
    )
    _accept_invitation(invitation, user)

    log_activity(
        db,
        actor_id=user.id,
        action="account.registered",
        target_type="account",
        target_name=user.full_name,
        target_id=user.id,
    )
    tokens = issue_token_pair(db, user)
    try:
        db.commit()
    except AlreadyExists as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        ) from exc
    db.refresh(user)
    return user, tokens


def firebase_session(
    db: FirestoreStore,
    claims: dict[str, Any],
    *,
    full_name: str | None = None,
    invitation_code: str | None = None,
) -> tuple[User, dict[str, str]]:
    """Resolve a verified Firebase identity to a FamDrive account and API session."""
    firebase_uid = claims["sub"]
    email_claim = claims.get("email")
    if not isinstance(email_claim, str) or not email_claim.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A verified email address is required",
        )
    email = email_claim.strip().lower()

    user = db.first(User, {"firebase_uid": firebase_uid})
    if user is None:
        user = db.first(User, {"email": email})
        if user is not None:
            if not claims.get("email_verified", False):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Verify your email address before linking this account",
                )
            if user.firebase_uid is not None and user.firebase_uid != firebase_uid:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This email is already linked to another Firebase account",
                )
            user.firebase_uid = firebase_uid
            user.password_hash = None
            user.is_verified = True
        else:
            invitation = _find_invitation(db, email, invitation_code)
            invited = invitation is not None
            name = (full_name or claims.get("name") or email.split("@", 1)[0]).strip()
            role = (
                invitation.role
                if invitation and invitation.role in {"admin", "member"}
                else "member"
            )
            user = User(
                full_name=name or email.split("@", 1)[0],
                email=email,
                password_hash=None,
                firebase_uid=firebase_uid,
                role=role,
                status="active" if invited else "pending",
                is_verified=bool(claims.get("email_verified", False)),
                storage_limit_bytes=settings.USER_STORAGE_LIMIT_BYTES,
            )
            db.add(user)
            db.flush()
            db.add(
                FamilyMembership(
                    user_id=user.id,
                    family_id="primary",
                    role=user.role,
                    status="active" if invited else "pending",
                    invited_by=invitation.invited_by if invitation else None,
                    approved_at=utcnow() if invited else None,
                )
            )
            _accept_invitation(invitation, user)
            log_activity(
                db,
                actor_id=user.id,
                action="account.registered",
                target_type="account",
                target_name=user.full_name,
                target_id=user.id,
            )

    if user.status == "suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended",
        )

    tokens = issue_token_pair(db, user)
    try:
        db.commit()
    except AlreadyExists as exc:
        db.rollback()
        concurrent_user = db.first(User, {"email": email})
        if concurrent_user is None or concurrent_user.firebase_uid != firebase_uid:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This email is already linked to another Firebase account",
            ) from exc
        if concurrent_user.status == "suspended":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is suspended",
            ) from exc
        user = concurrent_user
        tokens = issue_token_pair(db, user)
        db.commit()
    db.refresh(user)
    return user, tokens


def login_user(
    db: FirestoreStore, payload: LoginRequest
) -> tuple[User, dict[str, str]]:
    email = str(payload.email).strip().lower()
    user = db.first(User, {"email": email})
    if (
        user is None
        or user.password_hash is None
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if user.status == "suspended":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended")
    tokens = issue_token_pair(db, user)
    db.commit()
    return user, tokens


def refresh_tokens(db: FirestoreStore, raw_token: str) -> dict[str, str]:
    stored = db.first(RefreshToken, {"token_hash": hash_token(raw_token)})
    if stored is None or stored.revoked_at is not None or stored.expires_at <= utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    user = db.get(User, stored.user_id)
    if user is None or user.status == "suspended":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    stored.revoked_at = utcnow()  # rotation
    tokens = issue_token_pair(db, user)
    db.commit()
    return tokens


def revoke_refresh_token(db: FirestoreStore, raw_token: str) -> None:
    stored = db.first(RefreshToken, {"token_hash": hash_token(raw_token)})
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = utcnow()
        db.commit()


def forgot_password(db: FirestoreStore, payload: ForgotPasswordRequest) -> str:
    """Always return the same message; never disclose account existence."""
    message = "If the email exists, a password reset link has been sent."
    email = str(payload.email).strip().lower()
    user = db.first(User, {"email": email})
    if user is not None:
        raw = generate_refresh_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw),
                expires_at=utcnow() + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
            )
        )
        db.commit()
        link = f"reset-token:{raw}"  # client submits the token out-of-band
        email_service.send_email(email, "FamDrive password reset", f"Use this token to reset your password: {link}")
    return message


def reset_password(db: FirestoreStore, payload: ResetPasswordRequest) -> None:
    stored = db.first(
        PasswordResetToken, {"token_hash": hash_token(payload.token)}
    )
    if (
        stored is None
        or stored.used_at is not None
        or stored.expires_at <= utcnow()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )
    user = db.get(User, stored.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token")

    user.password_hash = hash_password(payload.password)
    stored.used_at = utcnow()
    for token in db.query(RefreshToken, {"user_id": user.id}):
        if token.revoked_at is None:
            token.revoked_at = utcnow()
    log_activity(
        db,
        actor_id=user.id,
        action="account.password_reset",
        target_type="account",
        target_name=user.full_name,
        target_id=user.id,
    )
    db.commit()


def verify_email(db: FirestoreStore, token: str) -> None:
    payload = decode_token(token, expected_type="verify_email")
    user = db.get(User, payload["sub"])
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token")
    user.is_verified = True
    db.commit()


def check_email_verification(user: User) -> None:
    if settings.EMAIL_VERIFICATION_REQUIRED and not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required",
        )
