"""Authentication business logic."""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, UserOut
from app.utils.security import create_access_token, hash_password, verify_password


def _build_auth_response(user: User) -> AuthResponse:
    token = create_access_token(subject=user.id, email=user.email, role=user.role)
    return AuthResponse(
        token=token,
        user=UserOut(id=user.id, email=user.email, name=user.name, role=user.role),
    )


def signup_user(db: Session, payload: SignupRequest) -> AuthResponse:
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # Always assign 'fan' role on public signup. Admin can only be created server-side.
    user = User(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role="fan",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    db.refresh(user)
    return _build_auth_response(user)


def login_user(db: Session, payload: LoginRequest) -> AuthResponse:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    return _build_auth_response(user)


def ensure_admin_user(db: Session, email: str, password: str, name: str = "Krikbuzz Admin") -> User:
    """Secure server-side mechanism to create or promote an admin user."""
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user:
        if user.role != "admin":
            user.role = "admin"
            db.commit()
            db.refresh(user)
        return user

    user = User(
        email=normalized_email,
        name=name.strip() or "Krikbuzz Admin",
        password_hash=hash_password(password),
        role="admin",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
