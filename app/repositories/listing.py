import logging
from typing import Any, Optional

from sqlalchemy import update
from sqlmodel import Session, func, select

from app.models.listing import Listing, ListingStatus

logger = logging.getLogger(__name__)


class ListingRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, listing_id: int) -> Optional[Listing]:
        return self.db.get(Listing, listing_id)

    def save_listing(self, listing: Listing) -> Listing:
        try:
            self.db.add(listing)
            self.db.commit()
            self.db.refresh(listing)
            return listing
        except Exception as e:
            logger.error(f"An error occurred while saving listing: {e}")
            self.db.rollback()
            raise

    def transition_listing(
        self,
        listing_id: int,
        from_status: ListingStatus,
        to_status: ListingStatus,
        **fields: Any,
    ) -> Listing | None:
        statement = (
            update(Listing)
            .where(Listing.id == listing_id, Listing.status == from_status)
            .values(status=to_status, **fields)
            .execution_options(synchronize_session=False)
        )
        with self.db.no_autoflush:
            result = self.db.execute(statement)
        if result.rowcount != 1:
            self.db.rollback()
            return None

        self.db.commit()
        self.db.expire_all()
        return self.db.get(Listing, listing_id)

    def get_active_listings(self) -> list[Listing]:
        statement = (
            select(Listing)
            .where(Listing.status == ListingStatus.ACTIVE)
            .order_by(Listing.id)
        )
        return list(self.db.exec(statement).all())

    def list_all(self, status: Optional[ListingStatus] = None) -> list[ListingStatus]:
        statement = select(Listing).order_by(Listing.id)
        if status is not None:
            statement = statement.where(Listing.status == status)
        return list(self.db.exec(statement).all())

    def get_moderation_queue(
        self, *, offset: int, limit: int
    ) -> tuple[list[Listing], int]:
        queue_statuses = (ListingStatus.PENDING, ListingStatus.PROVISIONAL)
        statement = (
            select(Listing)
            .where(Listing.status.in_(queue_statuses))
            .order_by(Listing.created_at, Listing.id)
        )
        total = self.db.exec(
            select(func.count()).select_from(Listing).where(
                Listing.status.in_(queue_statuses)
            )
        ).one()
        results = self.db.exec(statement.offset(offset).limit(limit)).all()
        return list(results), total

    def list_for_landlord(self, landlord_id: int) -> list[Listing]:
        statement = (
            select(Listing)
            .where(Listing.landlord_id == landlord_id)
            .order_by(Listing.created_at, Listing.id)
        )
        return list(self.db.exec(statement).all())
