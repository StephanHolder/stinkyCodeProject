"""The lifecycle statuses a listing can be in."""

from enum import Enum


class ListingStatus(str, Enum):
    PENDING = "pending"
    PROVISIONAL = "provisional"
    APPROVED = "approved"
    REJECTED = "rejected"
    ACTIVE = "active"
    INACTIVE = "inactive"
    ADMIN_DEACTIVATED = "admin_deactivated"
    WITHDRAWN = "withdrawn"
