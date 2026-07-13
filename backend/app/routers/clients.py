"""Client-business management endpoints.

Access control here is split between the route layer (role gates for
"can this role type ever do this") and the service layer (tenant/ownership
checks via `assert_client_business_access`, since that requires knowing
*which* client business is being touched).
"""

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.client_business import (
    ClientBusinessCreateRequest,
    ClientBusinessResponse,
    ClientBusinessUpdateRequest,
)
from app.services import client_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=list[ClientBusinessResponse])
async def list_clients(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ClientBusinessResponse]:
    """Agency roles see every client in their agency; client_owner sees
    just their own business."""
    clients = client_service.list_clients(db, user)
    return [ClientBusinessResponse.model_validate(client) for client in clients]


@router.post("", response_model=ClientBusinessResponse, status_code=status.HTTP_201_CREATED)
async def create_client(
    data: ClientBusinessCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_role(UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent)
    ),
) -> ClientBusinessResponse:
    client = client_service.create_client(db, user, data)
    return ClientBusinessResponse.model_validate(client)


@router.get("/{client_id}", response_model=ClientBusinessResponse)
async def get_client(
    client_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ClientBusinessResponse:
    client = client_service.get_client(db, user, client_id)
    return ClientBusinessResponse.model_validate(client)


@router.put("/{client_id}", response_model=ClientBusinessResponse)
async def update_client(
    client_id: int,
    data: ClientBusinessUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ClientBusinessResponse:
    client = client_service.update_client(db, user, client_id, data)
    return ClientBusinessResponse.model_validate(client)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(
    client_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.agency_owner, UserRole.agency_admin)),
) -> None:
    client_service.soft_delete_client(db, user, client_id)
