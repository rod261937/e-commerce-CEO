"""Authentication and authorization module.

Implements:
  - Secure password hashing with bcrypt (direct `bcrypt` library)
  - JWT access tokens (python-jose)
  - Token expiration
  - Role-Based Access Control (RBAC)
  - Protected API dependencies
  - Account lockout after failed login attempts
"""

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Set

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
import bcrypt
from jose import JWTError, jwt
from sqlalchemy.orm import Session, joinedload

from .database import SessionLocal, get_db
from . import models
from .schemas import TokenData

# ---------------------------------------------------------------------------
# Configuration from environment
# ---------------------------------------------------------------------------
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not SECRET_KEY or SECRET_KEY == "CHANGE_ME_WITH_A_LONG_RANDOM_SECRET_KEY_AT_LEAST_32_CHARS":
    # Generate a secure default for development only
    SECRET_KEY = secrets.token_urlsafe(32)

ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# ---------------------------------------------------------------------------
# Password hashing (bcrypt directly; passwords are validated to <=72 bytes
# at the schema layer, and we encode as UTF-8 here)
# ---------------------------------------------------------------------------
def _pw_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:72]

# ---------------------------------------------------------------------------
# OAuth2 scheme (Bearer token)
# ---------------------------------------------------------------------------
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------
def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return bcrypt.hashpw(_pw_bytes(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(_pw_bytes(plain_password), hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token. Raises JWTError if invalid."""
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])


# ---------------------------------------------------------------------------
# Database dependency
# ---------------------------------------------------------------------------
def get_db_session() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Current user dependency
# ---------------------------------------------------------------------------
async def get_current_user(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """Return the current authenticated user from the JWT token.

    Raises 401 if no valid token or user not found/inactive.
    """
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(token)
        username: Optional[str] = payload.get("sub")
        user_id: Optional[int] = payload.get("user_id")
        if username is None or user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token_data = TokenData(username=username, user_id=user_id)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(models.User).filter(models.User.id == token_data.user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is disabled",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check account lockout
    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is temporarily locked due to failed login attempts",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Record last login
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    return user


# ---------------------------------------------------------------------------
# Permission checking
# ---------------------------------------------------------------------------
def get_user_permissions(db: Session, user: models.User) -> Set[str]:
    """Return the set of permission names for a user (via their roles)."""
    permissions: Set[str] = set()
    if user.is_superuser:
        # Super admin gets all permissions
        all_perms = db.query(models.Permission).all()
        permissions = {p.name for p in all_perms}
        return permissions

    user_roles = (
        db.query(models.UserRole)
        .options(joinedload(models.UserRole.role).joinedload(models.Role.role_permissions).joinedload(models.RolePermission.permission))
        .filter(models.UserRole.user_id == user.id)
        .all()
    )
    for ur in user_roles:
        for rp in ur.role.role_permissions:
            if rp.permission:
                permissions.add(rp.permission.name)
    return permissions


def has_permission(permission_name: str):
    """Dependency factory: require a specific permission."""

    def _checker(
        current_user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> models.User:
        permissions = get_user_permissions(db, current_user)
        if permission_name not in permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission required: {permission_name}",
            )
        return current_user

    return _checker


def has_role(role_name: str):
    """Dependency factory: require a specific role."""

    def _checker(
        current_user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> models.User:
        user_roles = (
            db.query(models.UserRole)
            .join(models.Role)
            .filter(models.UserRole.user_id == current_user.id, models.Role.name == role_name)
            .all()
        )
        if not user_roles and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role required: {role_name}",
            )
        return current_user

    return _checker


def has_any_role(role_names: List[str]):
    """Dependency factory: require any of the specified roles."""

    def _checker(
        current_user: models.User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> models.User:
        if current_user.is_superuser:
            return current_user
        user_roles = (
            db.query(models.UserRole)
            .join(models.Role)
            .filter(
                models.UserRole.user_id == current_user.id,
                models.Role.name.in_(role_names),
            )
            .all()
        )
        if not user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"One of these roles required: {', '.join(role_names)}",
            )
        return current_user

    return _checker


# ---------------------------------------------------------------------------
# Audit logging helper
# ---------------------------------------------------------------------------
def log_audit(
    db: Session,
    user: Optional[models.User],
    action: str,
    resource_type: str,
    resource_id: Optional[int] = None,
    details: Optional[str] = None,
    request: Optional[Request] = None,
) -> None:
    """Write an audit log entry."""
    try:
        ip_address = None
        user_agent = None
        if request is not None:
            ip_address = request.client.host if request.client else None
            user_agent = request.headers.get("user-agent")

        entry = models.AuditLog(
            user_id=user.id if user else None,
            username=user.full_name if user else None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.add(entry)
        db.commit()
    except Exception:
        # Audit logging must never break the main request
        db.rollback()
