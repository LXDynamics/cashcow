"""
CashCow Web API Authentication - User authentication and authorization.
"""

from .database import db
from .models import (
    APIKey,
    APIKeyCreate,
    APIKeyResponse,
    LoginRequest,
    Permission,
    Token,
    TokenData,
    User,
    UserCreate,
    UserResponse,
    UserRole,
    UserUpdate,
)
from .permissions import (
    PermissionChecker,
    require_calculation_access,
    require_entity_access,
    require_report_access,
)
from .security import (
    create_access_token,
    create_refresh_token,
    get_current_user,
    require_admin,
    require_permission,
    require_role,
    verify_token,
)

__all__ = [
    # Models
    "User",
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "Token",
    "TokenData",
    "LoginRequest",
    "APIKey",
    "APIKeyCreate",
    "APIKeyResponse",
    "Permission",
    "UserRole",
    # Security functions
    "get_current_user",
    "require_permission",
    "require_role",
    "require_admin",
    "create_access_token",
    "create_refresh_token",
    "verify_token",
    # Database
    "db",
    # Permissions
    "PermissionChecker",
    "require_entity_access",
    "require_report_access",
    "require_calculation_access",
]
