import pytest
from sqlmodel import Session, select

from app.models.listing import Listing
from app.models.listing_status import ListingStatus
from app.models.user import User


@pytest.fixture
def landlord_data(test_engine):
    with Session(test_engine) as session:
        owner = User(username="owner", email="owner@example.com",
                     password="unused", role="landlord")
        other = User(username="other", email="other@example.com",
                     password="unused", role="landlord")
        student = User(username="stud", email="stud@example.com",
                       password="unused", role="student", student_id="202012345")
        session.add_all([owner, other, student])
        session.commit()

        def make(landlord, title, status, **extra):
            return Listing(
                landlord_id=landlord.id, title=title, area="st_augustine",
                price=3000, amenities="wifi", contact_phone="555-0100",
                contact_email="owner@example.com", status=status,
                created_at="2026-01-01T00:00:00+00:00", **extra,
            )

        listings = {
            "pending": make(owner, "Owner pending", ListingStatus.PENDING),
            "approved": make(owner, "Owner approved", ListingStatus.APPROVED),
            "rejected": make(owner, "Owner rejected", ListingStatus.REJECTED,
                             rejection_reason="Photos are missing"),
            "admin_deactivated": make(owner, "Owner blocked",
                                      ListingStatus.ADMIN_DEACTIVATED,
                                      deactivation_reason="Reported as a scam"),
            "others": make(other, "Someone else's listing", ListingStatus.APPROVED),
        }
        session.add_all(listings.values())
        session.commit()
        return {
            "owner": User(
                id=owner.id, username="owner", email="owner@example.com",
                password="unused", role="landlord",
            ),
            "student": User(
                id=student.id, username="stud", email="stud@example.com",
                password="unused", role="student", student_id="202012345",
            ),
            "listings": {k: v.id for k, v in listings.items()},
        }


def _login_as(monkeypatch, user):
    from app.dependencies.auth import get_current_user
    from app.main import app

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)


def _status_of(test_engine, listing_id):
    with Session(test_engine) as session:
        return session.get(Listing, listing_id).status


def test_landlord_page_shows_only_own_listings(api_client, landlord_data, monkeypatch):
    _login_as(monkeypatch, landlord_data["owner"])

    response = api_client.get("/landlord")

    assert response.status_code == 200
    assert "Owner pending" in response.text
    assert "Someone else&#39;s listing" not in response.text
    assert "Someone else's listing" not in response.text
    assert "ListingStatus." not in response.text


def test_students_cannot_open_landlord_page(api_client, landlord_data, monkeypatch):
    _login_as(monkeypatch, landlord_data["student"])

    assert api_client.get("/landlord").status_code == 403


def test_landlord_page_shows_admin_reasons(api_client, landlord_data, monkeypatch):
    _login_as(monkeypatch, landlord_data["owner"])

    response = api_client.get("/landlord")

    assert "Photos are missing" in response.text
    assert "Reported as a scam" in response.text


def test_landlord_can_post_a_listing_and_it_starts_pending(
    api_client, landlord_data, test_engine, monkeypatch
):
    _login_as(monkeypatch, landlord_data["owner"])

    response = api_client.post(
        "/landlord/listings",
        data={
            "title": "Brand new flat", "area": "mount_hope", "price": "1500",
            "amenities": "wifi, parking", "contact_phone": "555-0199",
            "contact_email": "owner@example.com",
        },
    )

    assert response.status_code == 200
    with Session(test_engine) as session:
        created = session.exec(
            select(Listing).where(Listing.title == "Brand new flat")
        ).one()
    assert created.status == ListingStatus.PENDING
    assert created.landlord_id == landlord_data["owner"].id


def test_landlord_can_activate_an_approved_listing(
    api_client, landlord_data, test_engine, monkeypatch
):
    _login_as(monkeypatch, landlord_data["owner"])
    listing_id = landlord_data["listings"]["approved"]

    api_client.post(f"/landlord/listings/{listing_id}/action", data={"action": "activate"})

    assert _status_of(test_engine, listing_id) == ListingStatus.ACTIVE


def test_invalid_landlord_action_leaves_status_unchanged(
    api_client, landlord_data, test_engine, monkeypatch
):
    _login_as(monkeypatch, landlord_data["owner"])
    listing_id = landlord_data["listings"]["pending"]

    api_client.post(f"/landlord/listings/{listing_id}/action", data={"action": "activate"})

    assert _status_of(test_engine, listing_id) == ListingStatus.PENDING


def test_landlord_cannot_act_on_another_landlords_listing(
    api_client, landlord_data, test_engine, monkeypatch
):
    _login_as(monkeypatch, landlord_data["owner"])
    listing_id = landlord_data["listings"]["others"]

    api_client.post(f"/landlord/listings/{listing_id}/action", data={"action": "activate"})

    assert _status_of(test_engine, listing_id) == ListingStatus.APPROVED


def test_landlord_cannot_use_admin_actions_from_landlord_page(
    api_client, landlord_data, test_engine, monkeypatch
):
    _login_as(monkeypatch, landlord_data["owner"])
    listing_id = landlord_data["listings"]["pending"]

    api_client.post(f"/landlord/listings/{listing_id}/action", data={"action": "approve"})

    assert _status_of(test_engine, listing_id) == ListingStatus.PENDING

def test_resubmit_clears_the_old_rejection_reason(
    api_client, landlord_data, test_engine, monkeypatch
):
    _login_as(monkeypatch, landlord_data["owner"])
    listing_id = landlord_data["listings"]["rejected"]

    api_client.post(f"/landlord/listings/{listing_id}/action", data={"action": "resubmit"})

    with Session(test_engine) as session:
        listing = session.get(Listing, listing_id)
    assert listing.status == ListingStatus.PENDING
    assert listing.rejection_reason is None