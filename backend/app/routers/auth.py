"""Authentication router."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, UserOut
from app.services.auth_service import login_user, signup_user
from app.utils.dependencies import get_current_user, get_db

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/signup", response_model=AuthResponse, status_code=200)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> AuthResponse:
    return signup_user(db, payload)


@router.post("/login", response_model=AuthResponse, status_code=200)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    return login_user(db, payload)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        role=current_user.role,
    )
