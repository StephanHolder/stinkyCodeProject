"""Listing CRUD, browse filters, messaging, and lifecycle transitions."""

from __future__ import annotations

from typing import Any

from sqlmodel import Session

from app.database import engine
from app.repositories.listing import ListingRepository
from app.services.housing_auth import get_user
from app.services.listing_service import ListingService

from app.repositories.message import MessageRepository
from app.services.message_service import MessageService

def _service(session: Session) -> ListingService:
    return ListingService(ListingRepository(session))

def submit_listing(
    landlord_id: int,
    *,
    title: str,
    area: str,
    price: int,
    amenities: str,
    contact_phone: str,
    contact_email: str,
    photos: str = "",
) -> dict[str, Any]:
    with Session(engine) as session:
        return _service(session).submit(
            get_user(landlord_id),
            title=title,
            area=area,
            price=price,
            amenities=amenities,
            contact_phone=contact_phone,
            contact_email=contact_email,
            photos=photos,
        )


def transition(
    actor_id: int,
    listing_id: int,
    action: str,
    *,
    rejection_reason: str | None = None,
    deactivation_reason: str | None = None,
) -> dict[str, Any]:
    with Session(engine) as session:
        return _service(session).transition(
            get_user(actor_id),
            listing_id,
            action,
            rejection_reason=rejection_reason,
            deactivation_reason=deactivation_reason,
        )


def browse_for_students(
    student_id: int,
    *,
    area: str | None = None,
    max_price: int | None = None,
    amenity: str | None = None,
) -> dict[str, Any]:
    with Session(engine) as session:
        return _service(session).browse_for_students(
            get_user(student_id), area=area, max_price=max_price, amenity=amenity
        )


def list_all(*, status: str | None = None) -> list[dict[str, Any]]:
    with Session(engine) as session:
        return _service(session).list_all(status)


def moderation_queue(*, page: int = 1, per_page: int = 20) -> dict[str, Any]:
    with Session(engine) as session:
        return _service(session).moderation_queue(page=page, per_page=per_page)


def list_for_landlord(landlord_id: int) -> dict[str, Any]:
    with Session(engine) as session:
        return _service(session).list_for_landlord(get_user(landlord_id))


def send_message(student_id: int, listing_id: int, body: str) -> dict[str, Any]:
    with Session(engine) as session:
        service = MessageService(ListingRepository(session), MessageRepository(session))
        return service.send(get_user(student_id), listing_id, body)
