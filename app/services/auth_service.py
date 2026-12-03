from typing import Optional

from sqlalchemy.exc import IntegrityError

from app.models.user import User, UserBase
from app.repositories.user import UserRepository
from app.utilities.security import (
    create_access_token,
    encrypt_password,
    verify_password,
)


class AuthService:
    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    def authenticate_user(self, identifier: str, password: str) -> Optional[str]:
        user = self.user_repo.get_by_student_id(identifier)
        if user is None:
            user = self.user_repo.get_by_username(identifier)
            if user and user.role == "student" and user.student_id and not user.provisional:
                return None
        if not user or not verify_password(plaintext_password=password, encrypted_password=user.password):
            return None
        access_token = create_access_token(data={"sub": f"{user.id}", "role": user.role})
        return access_token

    def register_user(
        self,
        username: str,
        email: str,
        password: str,
        role: str = "regular_user",
        student_type: Optional[str] = None,
        student_id: Optional[str] = None,
    ) -> User:
        if role == "student":
            if student_type not in {"provisional", "registered"}:
                raise ValueError("Choose a student account type")
            if student_type == "registered":
                student_id = (student_id or "").strip()
                if not student_id.isdigit():
                    raise ValueError("Enter a valid numeric student ID")
                if self.user_repo.get_by_student_id(student_id):
                    raise ValueError("That student ID is already linked to an account")
            else:
                student_id = None
            provisional = int(student_type == "provisional")
        elif role == "landlord":
            student_id = None
            provisional = 0
        elif role == "regular_user":
            provisional = 0
        else:
            raise ValueError("Choose either student or landlord")

        new_user = UserBase(
            username=username,
            email=email,
            password=encrypt_password(password),
            role=role,
            student_id=student_id,
            provisional=provisional,
        )
        return self.user_repo.create(new_user)

    def authenticate_student_account(self, user_id: int, student_id: str) -> User:
        student_id = student_id.strip()
        if not student_id.isdigit():
            raise ValueError("Enter a valid numeric student ID")

        user = self.user_repo.get_by_id(user_id)
        if not user or user.role != "student" or not user.provisional:
            raise ValueError("Only provisional student accounts can be authenticated")
        if self.user_repo.get_by_student_id(student_id):
            raise ValueError("That student ID is already linked to an account")
        try:
            return self.user_repo.update_student_id(user_id, student_id)
        except IntegrityError as exc:
            raise ValueError("That student ID is already linked to an account") from exc
