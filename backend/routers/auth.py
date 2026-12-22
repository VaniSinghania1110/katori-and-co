"""Authentication routes (Signup, Login, Me) using single-table DynamoDB + local backup."""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from services.auth_service import AuthError, AuthResponse, AuthService, UserPublic

router = APIRouter(prefix="/api/auth", tags=["auth"])


@lru_cache(maxsize=1)
def get_auth_service() -> AuthService:
    return AuthService()


class SignupPayload(BaseModel):
    name: str
    email: str
    password: str


class LoginPayload(BaseModel):
    email: str
    password: str


def extract_bearer_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None


def get_optional_user(request: Request) -> Optional[UserPublic]:
    token = extract_bearer_token(request)
    if not token:
        return None
    return get_auth_service().verify_token(token)


@router.post("/signup", response_model=AuthResponse)
def signup(payload: SignupPayload) -> AuthResponse:
    try:
        return get_auth_service().signup(payload.name, payload.email, payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginPayload) -> AuthResponse:
    try:
        return get_auth_service().login(payload.email, payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.get("/me", response_model=UserPublic)
def me(request: Request) -> UserPublic:
    user = get_optional_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated or session expired.")
    return user
