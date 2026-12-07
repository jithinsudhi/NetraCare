"""Toy authentication: opaque tokens held in memory. NOT real security."""
import secrets
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header

from .rules import Refusal


@dataclass
class User:
    role: str  # patient / staff / doctor
    name: str
    patient_id: Optional[str] = None
    doctor_id: Optional[str] = None


_sessions: dict[str, User] = {}


def create_token(user: User) -> str:
    token = secrets.token_urlsafe(24)
    _sessions[token] = user
    return token


def current_user(authorization: Optional[str] = Header(default=None)) -> User:
    if authorization and authorization.lower().startswith("bearer "):
        user = _sessions.get(authorization[7:].strip())
        if user:
            return user
    raise Refusal("NOT_LOGGED_IN", "Please log in first.", 401)


def require_role(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise Refusal("FORBIDDEN_ROLE", "Your role is not allowed to do this.", 403)
        return user

    return dep
