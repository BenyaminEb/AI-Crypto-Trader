"""Account management endpoints.

REST API for user management, API credentials,
and exchange connections.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from crypto_trader.api.deps.container import container
from crypto_trader.application.account.services import (
    AccountCommandService,
    AccountQueryService,
)

router = APIRouter(prefix="/api/v1/account", tags=["Account"])


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: str = Field(max_length=255)


class StoreCredentialRequest(BaseModel):
    user_id: str
    exchange: str
    api_key: str
    api_secret: str
    label: str = ""


class EstablishConnectionRequest(BaseModel):
    credential_id: str
    exchange: str
    is_testnet: bool = True


def get_account_query_service() -> AccountQueryService:
    return container.account_query_service()  # type: ignore[no-any-return]

def get_account_command_service() -> AccountCommandService:
    return container.account_command_service()  # type: ignore[no-any-return]


@router.post("/users")
async def create_user(
    request: CreateUserRequest,
    service: AccountCommandService = Depends(get_account_command_service),
) -> dict:
    """Create a new user account."""
    result = await service.create_user(
        username=request.username,
        email=request.email,
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    user = result.data
    return {
        "data": {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
        }
    }


@router.get("/users/{user_id}")
async def get_user(
    user_id: str,
    query_service: AccountQueryService = Depends(get_account_query_service),
) -> dict:
    """Get user details."""
    result = await query_service.get_user(user_id)
    if not result.success or result.data is None:
        raise HTTPException(status_code=404, detail="User not found")

    user = result.data
    return {
        "data": {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "is_active": user.is_active,
        }
    }


@router.post("/credentials")
async def store_credential(
    request: StoreCredentialRequest,
    service: AccountCommandService = Depends(get_account_command_service),
) -> dict:
    """Store encrypted exchange API credentials."""
    result = await service.store_api_credential(
        user_id=request.user_id,
        exchange=request.exchange,
        api_key_encrypted=request.api_key,
        api_secret_encrypted=request.api_secret,
        label=request.label,
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)

    return {"data": {"id": str(result.data.id), "exchange": result.data.exchange}}


@router.get("/users/{user_id}/credentials")
async def list_credentials(
    user_id: str,
    query_service: AccountQueryService = Depends(get_account_query_service),
) -> dict:
    """List all credentials for a user."""
    result = await query_service.get_api_credentials(user_id)
    credentials = result.data or []
    return {
        "data": [
            {
                "id": str(c.id),
                "exchange": c.exchange,
                "label": c.label,
                "is_active": c.is_active,
            }
            for c in credentials
        ]
    }


@router.post("/credentials/{credential_id}/revoke")
async def revoke_credential(
    credential_id: str,
    service: AccountCommandService = Depends(get_account_command_service),
) -> dict:
    """Revoke API credentials."""
    result = await service.revoke_api_credential(credential_id)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return {"data": {"id": credential_id, "status": "REVOKED"}}


@router.post("/connections")
async def establish_connection(
    request: EstablishConnectionRequest,
    service: AccountCommandService = Depends(get_account_command_service),
) -> dict:
    """Establish an exchange connection."""
    result = await service.establish_connection(
        credential_id=request.credential_id,
        exchange=request.exchange,
        is_testnet=request.is_testnet,
    )
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error)
    return {
        "data": {
            "id": str(result.data.id),
            "exchange": result.data.exchange,
            "status": result.data.status.value,
        }
    }
