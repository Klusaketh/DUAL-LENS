from fastapi import APIRouter, Request

from app.api.deps import Db
from app.schemas.security import SecurityOverview
from app.security.permissions import AdminUser
from app.security.refusals import client_address
from app.services import security_overview

router = APIRouter(prefix="/security", tags=["Security"])


@router.get("/overview")
def overview(request: Request, _admin: AdminUser, db: Db) -> SecurityOverview:
    """Numbers and states for the security page. No names, no content and no address of other people."""
    return security_overview.build(db, client_address(request))
