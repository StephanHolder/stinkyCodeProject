import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.dependencies.session import get_session
from app.main import app
from app.repositories.user import UserRepository
from app.services.auth_service import AuthService
from app.services.user_service import UserService
from app.utilities.security import verify_password


def test_save_password(test_session):
    repository = UserRepository(test_session)
    service = AuthService(repository)

    created = service.register_user("alice", "alice@example.com", "secret")
    saved = repository.get_by_username("alice")

    assert saved is not None
    assert created.id == saved.id
    assert saved.username == "alice"
    assert saved.email == "alice@example.com"
    assert saved.role == "regular_user"
    assert saved.password != "secret"
    assert verify_password("secret", saved.password)


def test_login(test_session):
    repository = UserRepository(test_session)
    service = AuthService(repository)
    service.register_user("alice", "alice@example.com", "secret")

    token = service.authenticate_user("alice", "secret")
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
    )

    assert payload["sub"] == str(repository.get_by_username("alice").id)
    assert payload["role"] == "regular_user"


def test_register_user(test_session):
    repository = UserRepository(test_session)
    auth_service = AuthService(repository)
    auth_service.register_user("alice", "alice@example.com", "secret")

    users = UserService(repository).get_all_users()

    assert len(users) == 1
    assert users[0].username == "alice"
    assert users[0].email == "alice@example.com"


def test_student_and_landlord_registration_and_provisional_authentication(test_session):
    repository = UserRepository(test_session)
    auth_service = AuthService(repository)
    landlord = auth_service.register_user(
        "owner", "owner@example.com", "secret", role="landlord"
    )
    registered_student = auth_service.register_user(
        "student", "student@example.com", "secret",
        role="student", student_type="registered", student_id="202012345",
    )
    provisional_student = auth_service.register_user(
        "incoming", "incoming@example.com", "secret",
        role="student", student_type="provisional",
    )
    another_provisional = auth_service.register_user(
        "incoming2", "incoming2@example.com", "secret",
        role="student", student_type="provisional",
    )

    assert landlord.role == "landlord"
    assert registered_student.role == "student"
    assert registered_student.student_id == "202012345"
    assert registered_student.provisional == 0
    assert provisional_student.role == "student"
    assert provisional_student.student_id is None
    assert provisional_student.provisional == 1
    assert auth_service.authenticate_user("202012345", "secret")
    assert auth_service.authenticate_user("student", "secret") is None
    assert auth_service.authenticate_user("incoming", "secret")

    auth_service.authenticate_student_account(provisional_student.id, "202099999")
    updated_student = repository.get_by_id(provisional_student.id)
    assert updated_student is not None
    assert updated_student.student_id == "202099999"
    assert updated_student.provisional == 0
    assert auth_service.authenticate_user("202099999", "secret")
    assert auth_service.authenticate_user("incoming", "secret") is None

    with pytest.raises(ValueError, match="already linked"):
        auth_service.authenticate_student_account(another_provisional.id, "202012345")

    with pytest.raises(ValueError, match="already linked"):
        auth_service.register_user(
            "duplicate", "duplicate@example.com", "secret",
            role="student", student_type="registered", student_id="202012345",
        )


def test_registration_login_and_later_student_id_authentication(test_session):
    def override_session():
        yield test_session

    app.dependency_overrides[get_session] = override_session
    client = TestClient(app)
    try:
        registration = client.post(
            "/register",
            data={
                "username": "incoming",
                "email": "incoming@example.com",
                "password": "secret",
                "role": "student",
                "student_type": "provisional",
            },
            follow_redirects=False,
        )
        assert registration.status_code == 303

        login = client.post(
            "/login",
            data={"username": "incoming", "password": "secret"},
            follow_redirects=False,
        )
        assert login.status_code == 303
        assert login.headers["location"].endswith("/app")

        authenticated = client.post(
            "/app/student-id",
            data={"student_id": "202099999"},
            follow_redirects=False,
        )
        assert authenticated.status_code == 303

        student_id_login = client.post(
            "/login",
            data={"username": "202099999", "password": "secret"},
            follow_redirects=False,
        )
        assert student_id_login.status_code == 303
        assert student_id_login.headers["location"].endswith("/app")
    finally:
        app.dependency_overrides.pop(get_session, None)
