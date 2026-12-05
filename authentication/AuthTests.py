"""Unit tests for authentication business logic."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from werkzeug.security import generate_password_hash

from authentication.AuthRepository import AuthRepository
from authentication.AuthService import AuthService
from shared.exceptions import InvalidCredentialsError, PermissionDeniedError


class AuthServiceTests(unittest.TestCase):
    def setUp(self):
        self.user_service = Mock()
        self.service = AuthService(Mock(), self.user_service, Mock())
        self.user = SimpleNamespace(
            userid=7,
            username="mara",
            password=generate_password_hash("correct-password"),
            active=True,
        )

    def test_authenticate_returns_user_with_valid_credentials(self):
        self.user_service.get_user_by_username.return_value = self.user

        result = self.service.authenticate("mara", "correct-password")

        self.assertIs(result, self.user)
        self.user_service.get_user_by_username.assert_called_once_with("mara")

    def test_authenticate_rejects_unknown_username(self):
        self.user_service.get_user_by_username.return_value = None

        with self.assertRaisesRegex(
            InvalidCredentialsError, "Invalid username or password."
        ):
            self.service.authenticate("unknown", "correct-password")

    def test_authenticate_rejects_incorrect_password(self):
        self.user_service.get_user_by_username.return_value = self.user

        with self.assertRaisesRegex(
            InvalidCredentialsError, "Invalid username or password."
        ):
            self.service.authenticate("mara", "incorrect-password")

    def test_authenticate_rejects_inactive_user(self):
        self.user.active = False
        self.user_service.get_user_by_username.return_value = self.user

        with self.assertRaisesRegex(PermissionDeniedError, "Account is disabled."):
            self.service.authenticate("mara", "correct-password")

    def test_get_user_by_user_id_delegates_to_user_service(self):
        self.user_service.get_user.return_value = self.user

        result = self.service.get_user(7)

        self.assertIs(result, self.user)
        self.user_service.get_user.assert_called_once_with(7)

    def test_register_creates_user_and_returns_it(self):
        self.user_service.create_user.return_value = (self.user, None)

        result = self.service.register(
            username="mara",
            password_hash="hashed-password",
            system_role_id=2,
            employee_id=11,
        )

        self.assertIs(result, self.user)
        self.user_service.create_user.assert_called_once_with(
            username="mara",
            system_role_id=2,
            employee_id=11,
            password_hash="hashed-password",
            force_password_reset=True,
            commit=False,
        )


class AuthRepositoryTests(unittest.TestCase):
    def test_commit_and_rollback_delegate_to_connection(self):
        connection = Mock()
        repository = AuthRepository(connection)

        repository.commit()
        repository.rollback()

        connection.commit.assert_called_once_with()
        connection.rollback.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
