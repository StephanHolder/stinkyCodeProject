"""Student-accommodation scenario JSON API (OpenAPI /docs)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services import housing_auth as auth
from app.services import listings
from app.utilities.query_params import OptionalIntQuery

router = APIRouter(tags=["student-accommodation"])


class LoginBody(BaseModel):
    email: str
    password: str


class ListingBody(BaseModel):
    title: str
    area: str
    price: int
    amenities: str = ""
    contact_phone: str
    contact_email: str
    photos: str = ""


class TransitionBody(BaseModel):
    action: str = Field(
        description="approve | provisionally_accept | reject | force_deactivate | activate | deactivate | resubmit | withdraw"
    )
    rejection_reason: str | None = None
    deactivation_reason: str | None = None


class MessageBody(BaseModel):
    listing_id: int
    body: str


def _actor_id(x_user_id: str | None) -> int:
    if not x_user_id:
        raise HTTPException(status_code=401, detail="X-User-Id header required")
    try:
        return int(x_user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="X-User-Id must be int") from exc


@router.post("/auth/login")
def login(body: LoginBody) -> dict[str, Any]:
    user = auth.login(body.email, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="invalid credentials")
    return {"user": user}


@router.post("/landlord/listings")
def submit(
    body: ListingBody, x_user_id: str | None = Header(default=None)
) -> dict[str, Any]:
    result = listings.submit_listing(
        _actor_id(x_user_id),
        title=body.title,
        area=body.area,
        price=body.price,
        amenities=body.amenities,
        contact_phone=body.contact_phone,
        contact_email=body.contact_email,
        photos=body.photos,
    )
    if not result.get("ok"):
        if result.get("code") == "forbidden":
            raise HTTPException(status_code=403, detail=result.get("error"))
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.post("/listings/{listing_id}/transition")
def transition(
    listing_id: int,
    body: TransitionBody,
    x_user_id: str | None = Header(default=None),
) -> dict[str, Any]:
    result = listings.transition(
        _actor_id(x_user_id),
        listing_id,
        body.action,
        rejection_reason=body.rejection_reason,
        deactivation_reason=body.deactivation_reason,
    )
    if not result.get("ok"):
        code = result.get("code")
        if code == "listing_not_found":
            raise HTTPException(status_code=404, detail=result.get("error"))
        if code == "invalid_transition":
            raise HTTPException(status_code=409, detail=result.get("error"))
        if code in {"forbidden", "unknown_user"}:
            status_code = 401 if code == "unknown_user" else 403
            raise HTTPException(status_code=status_code, detail=result.get("error"))
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.get("/student/listings")
def browse(
    area: str | None = None,
    max_price: OptionalIntQuery = None,
    amenity: str | None = None,
    x_user_id: str | None = Header(default=None),
) -> dict[str, Any]:
    result = listings.browse_for_students(
        _actor_id(x_user_id), area=area, max_price=max_price, amenity=amenity
    )
    if not result.get("ok"):
        raise HTTPException(status_code=403, detail=result.get("error"))
    return result


@router.get("/admin/listings")
def admin_list(
    status: str | None = None, x_user_id: str | None = Header(default=None)
) -> dict[str, Any]:
    actor = auth.get_user(_actor_id(x_user_id))
    if not actor or actor["role"] != "admin":
        raise HTTPException(status_code=403, detail="admin only")
    try:
        return {"listings": listings.list_all(status=status)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/admin/listings/queue")
def admin_moderation_queue(
    page: int = 1,
    per_page: int = 20,
    x_user_id: str | None = Header(default=None),
) -> dict[str, Any]:
    actor = auth.get_user(_actor_id(x_user_id))
    if not actor or actor["role"] != "admin":
        raise HTTPException(status_code=403, detail="admin only")
    if page < 1 or per_page < 1 or per_page > 100:
        raise HTTPException(
            status_code=400,
            detail="page must be positive and per_page must be between 1 and 100",
        )
    return listings.moderation_queue(page=page, per_page=per_page)


@router.get("/landlord/listings")
def landlord_listings(x_user_id: str | None = Header(default=None)) -> dict[str, Any]:
    actor_id = _actor_id(x_user_id)
    result = listings.list_for_landlord(actor_id)
    if not result.get("ok"):
        raise HTTPException(status_code=403, detail=result.get("error"))
    return result


@router.post("/student/messages")
def message(
    body: MessageBody, x_user_id: str | None = Header(default=None)
) -> dict[str, Any]:
    result = listings.send_message(
        _actor_id(x_user_id), body.listing_id, body.body
    )
    if not result.get("ok"):
        if result.get("code") == "listing_not_found":
            raise HTTPException(status_code=404, detail=result.get("error"))
        if result.get("code") == "forbidden":
            raise HTTPException(status_code=403, detail=result.get("error"))
        if result.get("code") == "messaging_closed":
            raise HTTPException(status_code=409, detail=result.get("error"))
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result
