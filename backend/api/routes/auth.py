"""Authentication routes: student registration, login, admin login, and profile."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user
from backend.core.logging_config import logger
from backend.core.security import create_access_token, hash_password, verify_password
from backend.db.models import User
from backend.db.session import get_db
from backend.schemas.auth import (
    LoginRequest,
    StudentRegisterRequest,
    TokenResponse,
    UserOut,
    UserProfileUpdate,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _issue_token_response(user: User) -> TokenResponse:
    token = create_access_token(
        subject=str(user.id),
        role=user.role,
        extra_claims={"email": user.email, "name": user.full_name},
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_student(
    payload: StudentRegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new student account with securely hashed password."""
    normalized_email = payload.email.lower().strip()
    existing_email = db.query(User).filter(User.email == normalized_email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this university email already exists.",
        )

    normalized_sid = payload.student_id.strip()
    existing_sid = db.query(User).filter(User.student_id == normalized_sid).first()
    if existing_sid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This Student ID is already registered.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        student_id=normalized_sid,
        department=payload.department.strip() if payload.department else None,
        semester=payload.semester.strip() if payload.semester else None,
        role="student",
        hashed_password=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    logger.info("Registered new student email=%s student_id=%s", user.email, user.student_id)
    return _issue_token_response(user)


@router.post("/login", response_model=TokenResponse)
def login_user(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate a student or administrator and return a JWT token."""
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )

    logger.info("User logged in email=%s role=%s", user.email, user.role)
    return _issue_token_response(user)


@router.post("/admin/login", response_model=TokenResponse)
def login_admin(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate specifically into the Administrator portal."""
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator email or password.",
        )
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account does not have administrator privileges.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account is inactive.",
        )

    logger.info("Administrator logged in email=%s", user.email)
    return _issue_token_response(user)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's profile."""
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update editable profile fields for the authenticated user."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.department is not None:
        current_user.department = payload.department.strip() or None
    if payload.semester is not None:
        current_user.semester = payload.semester.strip() or None

    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)
