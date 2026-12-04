"""Public and authenticated authentication endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.api.deps import CurrentUser, DbDep
from app.api.rate_limit import rate_limit
from app.config import settings
from app.schemas.common import MessageResponse
from app.schemas.auth import (
    AuthResponse,
    FirebaseSessionRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RefreshResponse,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.schemas.user import UserResponse
from app.services import auth as auth_service
from app.services.usage import user_response
from app.core.security import verify_firebase_id_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED
)
@rate_limit(settings.REGISTER_RATE_LIMIT)
def register(payload: RegisterRequest, request: Request, db: DbDep) -> AuthResponse:
    user, tokens = auth_service.register_user(db, payload)
    return AuthResponse(user=user_response(user, db), **tokens)


@router.post("/login", response_model=AuthResponse)
@rate_limit(settings.LOGIN_RATE_LIMIT)
def login(payload: LoginRequest, request: Request, db: DbDep) -> AuthResponse:
    user, tokens = auth_service.login_user(db, payload)
    return AuthResponse(user=user_response(user, db), **tokens)


@router.post("/firebase-session", response_model=AuthResponse)
@rate_limit(settings.LOGIN_RATE_LIMIT)
def firebase_session(
    payload: FirebaseSessionRequest,
    request: Request,
    db: DbDep,
) -> AuthResponse:
    claims = verify_firebase_id_token(payload.id_token)
    user, tokens = auth_service.firebase_session(
        db,
        claims,
        full_name=payload.full_name,
        invitation_code=payload.invitation_code,
    )
    return AuthResponse(user=user_response(user, db), **tokens)


@router.post("/refresh", response_model=RefreshResponse)
def refresh(payload: RefreshRequest, db: DbDep) -> RefreshResponse:
    return RefreshResponse(**auth_service.refresh_tokens(db, payload.refresh_token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: LogoutRequest, db: DbDep) -> Response:
    auth_service.revoke_refresh_token(db, payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@rate_limit(settings.FORGOT_PASSWORD_RATE_LIMIT)
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: DbDep) -> MessageResponse:
    return MessageResponse(message=auth_service.forgot_password(db, payload))


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: DbDep) -> MessageResponse:
    auth_service.reset_password(db, payload)
    return MessageResponse(message="Password has been reset. Please sign in again.")


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(payload: VerifyEmailRequest, db: DbDep) -> MessageResponse:
    auth_service.verify_email(db, payload.token)
    return MessageResponse(message="Email verified")


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser, db: DbDep) -> UserResponse:
    return user_response(user, db)
