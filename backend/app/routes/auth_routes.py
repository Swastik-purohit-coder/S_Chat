"""Authentication and profile REST routes."""

from fastapi import APIRouter, Body, Depends, Request, Response
from sqlalchemy.orm import Session

from app.controllers import auth_controller
from app.core.database import get_db
from app.models.user import User
from app.routes.dependencies import get_current_user
from app.schemas.auth_schema import (
    AuthTokenResponse,
    LoginRequest,
    LogoutResponse,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    UserResponse,
)

router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"],
)


@router.post("/register", response_model=AuthTokenResponse, status_code=201)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    return auth_controller.register(db, payload, response)


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    return auth_controller.login(db, payload, response)


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = Body(default=None),
    db: Session = Depends(get_db),
):
    return auth_controller.refresh(db, request, response, payload)


@router.post("/logout", response_model=LogoutResponse)
def logout(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = Body(default=None),
    db: Session = Depends(get_db),
):
    return auth_controller.logout(db, request, response, payload)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return auth_controller.get_me(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return auth_controller.update_me(db, current_user, payload)
