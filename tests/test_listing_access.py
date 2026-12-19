import pytest
from sqlmodel import Session, select

from app.models.listing import Listing
from app.models.listing_status import ListingStatus
from app.models.message import Message
from app.models.user import User


@pytest.fixture
def listing_api_data(test_engine):
    with Session(test_engine) as session:
        users = {
            "admin": User(
                username="admin",
                email="admin@example.com",
                password="unused",
                role="admin",
            ),
            "owner": User(
                username="owner",
                email="owner@example.com",
                password="unused",
                role="landlord",
            ),
            "other_landlord": User(
                username="other",
                email="other@example.com",
                password="unused",
                role="landlord",
            ),
            "registered": User(
                username="registered",
                email="registered@example.com",
                password="unused",
                role="student",
                student_id="202012345",
            ),
            "provisional": User(
                username="provisional",
                email="provisional@example.com",
                password="unused",
                role="student",
                provisional=1,
            ),
            "ineligible": User(
                username="ineligible",
                email="ineligible@example.com",
                password="unused",
                role="student",
            ),
        }
        session.add_all(users.values())
        session.commit()

        listings = {
            "pending": Listing(
                landlord_id=users["owner"].id,
                title="Pending home",
                area="st_augustine",
                price=3000,
                amenities="wifi",
                contact_phone="555-0101",
                contact_email="owner@example.com",
                status=ListingStatus.PENDING,
                created_at="2026-01-01T00:00:00+00:00",
            ),
            "active": Listing(
                landlord_id=users["owner"].id,
                title="Active home",
                area="st_augustine",
                price=3500,
                amenities="wifi,parking",
                contact_phone="555-0102",
                contact_email="owner@example.com",
                status=ListingStatus.ACTIVE,
                created_at="2026-01-02T00:00:00+00:00",
            ),
            "inactive": Listing(
                landlord_id=users["owner"].id,
                title="Inactive home",
                area="mount_hope",
                price=2800,
                amenities="wifi",
                contact_phone="555-0103",
                contact_email="owner@example.com",
                status=ListingStatus.INACTIVE,
                created_at="2026-01-03T00:00:00+00:00",
            ),
            "provisional": Listing(
                landlord_id=users["owner"].id,
                title="Provisional home",
                area="mount_hope",
                price=3200,
                amenities="wifi",
                contact_phone="555-0104",
                contact_email="owner@example.com",
                status=ListingStatus.PROVISIONAL,
                created_at="2026-01-04T00:00:00+00:00",
            ),
            "approved": Listing(
                landlord_id=users["owner"].id,
                title="Approved home",
                area="mount_hope",
                price=3300,
                amenities="wifi",
                contact_phone="555-0105",
                contact_email="owner@example.com",
                status=ListingStatus.APPROVED,
                created_at="2026-01-05T00:00:00+00:00",
            ),
            "rejected": Listing(
                landlord_id=users["owner"].id,
                title="Rejected home",
                area="mount_hope",
                price=3400,
                amenities="wifi",
                contact_phone="555-0106",
                contact_email="owner@example.com",
                status=ListingStatus.REJECTED,
                created_at="2026-01-06T00:00:00+00:00",
            ),
        }
        session.add_all(listings.values())
        session.commit()

        return {
            "users": {key: user.id for key, user in users.items()},
            "listings": {key: listing.id for key, listing in listings.items()},
        }


def _headers(user_id):
    return {"X-User-Id": str(user_id)}


def test_registered_students_browse_only_active_listings_with_contact(
    api_client, listing_api_data
):
    response = api_client.get(
        "/api/student/listings",
        headers=_headers(listing_api_data["users"]["registered"]),
    )

    assert response.status_code == 200
    result = response.json()["listings"]
    assert [listing["title"] for listing in result] == ["Active home"]
    assert result[0]["contact_phone"] == "555-0102"
    assert result[0]["contact_email"] == "owner@example.com"


def test_empty_price_filter_is_ignored(api_client, listing_api_data):
    response = api_client.get(
        "/api/student/listings?max_price=",
        headers=_headers(listing_api_data["users"]["registered"]),
    )

    assert response.status_code == 200
    assert [listing["title"] for listing in response.json()["listings"]] == [
        "Active home"
    ]


def test_authenticated_student_can_browse_from_home_page(
    api_client, listing_api_data, test_engine, monkeypatch
):
    from app import database
    from app.dependencies.auth import get_current_user
    from app.main import app

    monkeypatch.setattr(database, "engine", test_engine)
    with Session(test_engine) as session:
        student = session.get(User, listing_api_data["users"]["registered"])
    monkeypatch.setitem(
        app.dependency_overrides, get_current_user, lambda: student
    )

    response = api_client.get(
        "/app?area=st_augustine&max_price=&amenity=wifi"
    )

    assert response.status_code == 200
    assert "Active home" in response.text
    assert 'action="/app"' in response.text


def test_provisional_students_browse_active_listings_without_contact(
    api_client, listing_api_data
):
    response = api_client.get(
        "/api/student/listings",
        headers=_headers(listing_api_data["users"]["provisional"]),
    )

    assert response.status_code == 200
    result = response.json()["listings"]
    assert [listing["title"] for listing in result] == ["Active home"]
    assert "contact_phone" not in result[0]
    assert "contact_email" not in result[0]


def test_student_without_registered_or_provisional_eligibility_is_denied(
    api_client, listing_api_data
):
    response = api_client.get(
        "/api/student/listings",
        headers=_headers(listing_api_data["users"]["ineligible"]),
    )

    assert response.status_code == 403


def test_landlord_cannot_transition_another_landlords_listing(
    api_client, listing_api_data, test_engine
):
    listing_id = listing_api_data["listings"]["active"]
    response = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=_headers(listing_api_data["users"]["other_landlord"]),
        json={"action": "deactivate"},
    )

    assert response.status_code == 403
    with Session(test_engine) as session:
        assert session.get(Listing, listing_id).status is ListingStatus.ACTIVE


def test_transition_route_reports_invalid_transition_and_missing_listing(
    api_client, listing_api_data
):
    pending_id = listing_api_data["listings"]["pending"]
    invalid_transition = api_client.post(
        f"/api/listings/{pending_id}/transition",
        headers=_headers(listing_api_data["users"]["owner"]),
        json={"action": "activate"},
    )
    missing_listing = api_client.post(
        "/api/listings/9999/transition",
        headers=_headers(listing_api_data["users"]["owner"]),
        json={"action": "activate"},
    )
    unknown_action = api_client.post(
        f"/api/listings/{pending_id}/transition",
        headers=_headers(listing_api_data["users"]["owner"]),
        json={"action": "publish"},
    )

    assert invalid_transition.status_code == 409
    assert invalid_transition.json()["detail"] == (
        "cannot activate a listing that is pending"
    )
    assert missing_listing.status_code == 404
    assert unknown_action.status_code == 400


def test_admin_approval_then_owner_activation_work_through_api(
    api_client, listing_api_data
):
    listing_id = listing_api_data["listings"]["pending"]
    approved = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=_headers(listing_api_data["users"]["admin"]),
        json={"action": "approve"},
    )
    activated = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=_headers(listing_api_data["users"]["owner"]),
        json={"action": "activate"},
    )

    assert approved.status_code == 200
    assert approved.json()["listing"]["status"] == ListingStatus.APPROVED.value
    assert activated.status_code == 200
    assert activated.json()["listing"]["status"] == ListingStatus.ACTIVE.value


def test_messages_require_eligibility_and_an_active_listing(
    api_client, listing_api_data, test_engine
):
    headers = _headers(listing_api_data["users"]["registered"])
    sent = api_client.post(
        "/api/student/messages",
        headers=headers,
        json={
            "listing_id": listing_api_data["listings"]["active"],
            "body": "Is this still available?",
        },
    )
    closed_listing = api_client.post(
        "/api/student/messages",
        headers=headers,
        json={
            "listing_id": listing_api_data["listings"]["pending"],
            "body": "Is this still available?",
        },
    )
    ineligible_student = api_client.post(
        "/api/student/messages",
        headers=_headers(listing_api_data["users"]["ineligible"]),
        json={
            "listing_id": listing_api_data["listings"]["active"],
            "body": "Is this still available?",
        },
    )

    assert sent.status_code == 200
    assert closed_listing.status_code == 409
    assert ineligible_student.status_code == 403
    with Session(test_engine) as session:
        messages = session.exec(select(Message)).all()
        assert len(messages) == 1
        assert messages[0].listing_id == listing_api_data["listings"]["active"]


@pytest.mark.parametrize(
    ("listing_key", "action", "expected_status"),
    [
        ("pending", "approve", ListingStatus.APPROVED),
        ("pending", "provisionally_accept", ListingStatus.PROVISIONAL),
        ("pending", "reject", ListingStatus.REJECTED),
        ("provisional", "approve", ListingStatus.APPROVED),
        ("provisional", "reject", ListingStatus.REJECTED),
        ("active", "force_deactivate", ListingStatus.ADMIN_DEACTIVATED),
        ("approved", "force_deactivate", ListingStatus.ADMIN_DEACTIVATED),
    ],
)
def test_admin_moderation_transitions(
    api_client, listing_api_data, listing_key, action, expected_status
):
    body = {"action": action}
    if action == "reject":
        body["rejection_reason"] = "Listing needs correction"
    elif action == "force_deactivate":
        body["deactivation_reason"] = "Policy violation"
    response = api_client.post(
        f"/api/listings/{listing_api_data['listings'][listing_key]}/transition",
        headers=_headers(listing_api_data["users"]["admin"]),
        json=body,
    )

    assert response.status_code == 200
    assert response.json()["listing"]["status"] == expected_status.value


@pytest.mark.parametrize(
    ("path", "method"),
    [
        ("/api/admin/listings", "get"),
        ("/api/admin/listings/queue", "get"),
    ],
)
@pytest.mark.parametrize("user_key", ["owner", "registered"])
def test_non_admins_are_denied_from_admin_api_endpoints(
    api_client, listing_api_data, path, method, user_key
):
    response = getattr(api_client, method)(
        path, headers=_headers(listing_api_data["users"][user_key])
    )

    assert response.status_code == 403


def test_non_admin_is_denied_from_admin_page(
    api_client, listing_api_data, monkeypatch
):
    from app.dependencies.auth import get_current_user
    from app.main import app
    from app.models.user import User

    user = User(
        id=listing_api_data["users"]["registered"],
        username="registered",
        email="registered@example.com",
        password="unused",
        role="student",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    response = api_client.get("/admin")
    moderation = api_client.post(
        f"/admin/listings/{listing_api_data['listings']['pending']}/moderate",
        data={"action": "approve"},
    )

    assert response.status_code == 403
    assert moderation.status_code == 403


def test_admin_page_renders_listing_status_values(
    api_client, listing_api_data, monkeypatch
):
    from app.dependencies.auth import get_current_user
    from app.main import app
    from app.models.user import User

    user = User(
        id=listing_api_data["users"]["admin"],
        username="admin",
        email="admin@example.com",
        password="unused",
        role="admin",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    response = api_client.get("/admin")

    assert response.status_code == 200
    assert ">pending<" in response.text
    assert ">provisional<" in response.text
    assert "ListingStatus." not in response.text
    assert 'value="approve"' in response.text
    assert 'value="provisionally_accept"' in response.text
    assert 'name="rejection_reason" required' in response.text
    assert 'value="reject"' in response.text
    assert 'name="deactivation_reason" required' in response.text
    assert "Force deactivate" in response.text


@pytest.mark.parametrize(
    ("action", "expected_status"),
    [
        ("approve", ListingStatus.APPROVED),
        ("provisionally_accept", ListingStatus.PROVISIONAL),
        ("reject", ListingStatus.REJECTED),
    ],
)
def test_admin_can_moderate_from_admin_page(
    api_client, listing_api_data, test_engine, monkeypatch, action, expected_status
):
    from app.dependencies.auth import get_current_user
    from app.main import app
    from app.models.user import User

    admin = User(
        id=listing_api_data["users"]["admin"],
        username="admin",
        email="admin@example.com",
        password="unused",
        role="admin",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: admin)
    listing_id = listing_api_data["listings"]["pending"]

    response = api_client.post(
        f"/admin/listings/{listing_id}/moderate",
        data={
            "action": action,
            "rejection_reason": (
                "Listing needs correction" if action == "reject" else ""
            ),
            "deactivation_reason": (
                "Policy violation" if action == "force_deactivate" else ""
            ),
        },
    )

    assert response.status_code == 200
    assert "Listing " in response.text
    with Session(test_engine) as session:
        assert session.get(Listing, listing_id).status is expected_status


def test_admin_can_force_deactivate_from_admin_page(
    api_client, listing_api_data, test_engine, monkeypatch
):
    from app.dependencies.auth import get_current_user
    from app.main import app
    from app.models.user import User

    admin = User(
        id=listing_api_data["users"]["admin"],
        username="admin",
        email="admin@example.com",
        password="unused",
        role="admin",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: admin)
    listing_id = listing_api_data["listings"]["active"]

    response = api_client.post(
        f"/admin/listings/{listing_id}/moderate",
        data={
            "action": "force_deactivate",
            "deactivation_reason": "Safety concern",
        },
    )

    assert response.status_code == 200
    with Session(test_engine) as session:
        listing = session.get(Listing, listing_id)
        assert listing.status is ListingStatus.ADMIN_DEACTIVATED
        assert listing.deactivation_reason == "Safety concern"


def test_moderation_queue_is_oldest_first_and_includes_provisional(
    api_client, listing_api_data
):
    headers = _headers(listing_api_data["users"]["admin"])
    first_page = api_client.get(
        "/api/admin/listings/queue?page=1&per_page=1", headers=headers
    )
    second_page = api_client.get(
        "/api/admin/listings/queue?page=2&per_page=1", headers=headers
    )

    assert first_page.status_code == second_page.status_code == 200
    assert first_page.json()["total"] == 2
    assert first_page.json()["listings"][0]["id"] == listing_api_data["listings"]["pending"]
    assert second_page.json()["listings"][0]["id"] == listing_api_data["listings"]["provisional"]


def test_rejection_reason_is_required_and_owner_scoped(
    api_client, listing_api_data
):
    listing_id = listing_api_data["listings"]["pending"]
    admin_headers = _headers(listing_api_data["users"]["admin"])
    owner_headers = _headers(listing_api_data["users"]["owner"])

    missing_reason = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=admin_headers,
        json={"action": "reject"},
    )
    blank_reason = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=admin_headers,
        json={"action": "reject", "rejection_reason": "   "},
    )
    rejected = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=admin_headers,
        json={"action": "reject", "rejection_reason": "  Incomplete details  "},
    )
    owner_listing = next(
        listing
        for listing in api_client.get(
            "/api/landlord/listings", headers=owner_headers
        ).json()["listings"]
        if listing["id"] == listing_id
    )
    other_owner_listings = api_client.get(
        "/api/landlord/listings",
        headers=_headers(listing_api_data["users"]["other_landlord"]),
    )

    assert missing_reason.status_code == blank_reason.status_code == 400
    assert rejected.status_code == 200
    assert owner_listing["rejection_reason"] == "Incomplete details"
    assert all(
        listing["id"] != listing_id
        for listing in other_owner_listings.json()["listings"]
    )


@pytest.mark.parametrize(
    ("listing_key", "action", "user_key", "expected_code"),
    [
        ("rejected", "approve", "admin", 409),
        ("approved", "approve", "admin", 409),
        ("pending", "force_deactivate", "admin", 409),
        ("pending", "withdraw", "admin", 403),
    ],
)
def test_invalid_moderation_transitions_fail(
    api_client, listing_api_data, listing_key, action, user_key, expected_code
):
    response = api_client.post(
        f"/api/listings/{listing_api_data['listings'][listing_key]}/transition",
        headers=_headers(listing_api_data["users"][user_key]),
        json={"action": action},
    )

    assert response.status_code == expected_code


def test_force_deactivation_reason_is_required_and_owner_scoped(
    api_client, listing_api_data
):
    listing_id = listing_api_data["listings"]["active"]
    admin_headers = _headers(listing_api_data["users"]["admin"])
    owner_headers = _headers(listing_api_data["users"]["owner"])

    missing_reason = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=admin_headers,
        json={"action": "force_deactivate"},
    )
    blank_reason = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=admin_headers,
        json={"action": "force_deactivate", "deactivation_reason": "   "},
    )
    deactivated = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=admin_headers,
        json={"action": "force_deactivate", "deactivation_reason": "  Safety concern  "},
    )
    owner_listings = api_client.get("/api/landlord/listings", headers=owner_headers)
    other_landlord_listings = api_client.get(
        "/api/landlord/listings",
        headers=_headers(listing_api_data["users"]["other_landlord"]),
    )
    student_listings = api_client.get(
        "/api/landlord/listings",
        headers=_headers(listing_api_data["users"]["registered"]),
    )

    assert missing_reason.status_code == blank_reason.status_code == 400
    assert deactivated.status_code == 200
    assert deactivated.json()["listing"]["admin_deactivated_by_id"] == listing_api_data["users"]["admin"]
    reason_listing = next(
        listing
        for listing in owner_listings.json()["listings"]
        if listing["id"] == listing_id
    )
    assert reason_listing["deactivation_reason"] == "Safety concern"
    assert reason_listing["admin_deactivated_at"]
    assert all(
        listing["id"] != listing_id
        for listing in other_landlord_listings.json()["listings"]
    )
    assert student_listings.status_code == 403

    second_deactivation = api_client.post(
        f"/api/listings/{listing_api_data['listings']['approved']}/transition",
        headers=admin_headers,
        json={"action": "force_deactivate", "deactivation_reason": "Policy violation"},
    )
    second_listing = next(
        listing
        for listing in api_client.get(
            "/api/landlord/listings", headers=owner_headers
        ).json()["listings"]
        if listing["id"] == listing_api_data["listings"]["approved"]
    )
    assert second_deactivation.status_code == 200
    assert second_listing["deactivation_reason"] == "Policy violation"


def test_landlord_cannot_reactivate_admin_deactivated_listing(
    api_client, listing_api_data
):
    listing_id = listing_api_data["listings"]["active"]
    api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=_headers(listing_api_data["users"]["admin"]),
        json={"action": "force_deactivate", "deactivation_reason": "Safety concern"},
    )

    response = api_client.post(
        f"/api/listings/{listing_id}/transition",
        headers=_headers(listing_api_data["users"]["owner"]),
        json={"action": "activate"},
    )

    assert response.status_code == 409


def test_approved_listings_are_not_publicly_visible(api_client, listing_api_data):
    approved_id = listing_api_data["listings"]["pending"]
    response = api_client.post(
        f"/api/listings/{approved_id}/transition",
        headers=_headers(listing_api_data["users"]["admin"]),
        json={"action": "approve"},
    )
    browse = api_client.get(
        "/api/student/listings",
        headers=_headers(listing_api_data["users"]["registered"]),
    )

    assert response.status_code == 200
    assert approved_id not in {listing["id"] for listing in browse.json()["listings"]}
