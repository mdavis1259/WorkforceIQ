import os
import sqlite3
import tempfile
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

from werkzeug.security import check_password_hash

from authentication.AuthRouteTests import PASSWORD, PASSWORD_HASH, RouteTestCase

from user_management.User import User
from user_management.UserRepository import UserRepository
from user_management.UserService import UserService

from shared.exceptions import (
    ValidationError,
    NotFoundError,
    InvalidStateError
)


class UserManagementTests(unittest.TestCase):

    def setUp(self):

        self.temp_directory = tempfile.TemporaryDirectory()

        self.database_path = os.path.join(
            self.temp_directory.name,
            "users.db"
        )

        self.create_test_database()

        self.connection = sqlite3.connect(
            self.database_path
        )

        self.connection.row_factory = sqlite3.Row

        self.repository = UserRepository(
            self.connection
        )

        self.service = UserService(
            self.repository
        )

    def tearDown(self):

        self.connection.close()

        self.temp_directory.cleanup()

    def create_test_database(self):

        connection = sqlite3.connect(
            self.database_path
        )

        connection.executescript(
            """
            CREATE TABLE Users(
                userid INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                system_role_id INTEGER NOT NULL,
                employee_id INTEGER NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                force_password_reset INTEGER NOT NULL DEFAULT 1
            );
            """
        )

        connection.execute(
            """
            INSERT INTO Users(
                username,
                password,
                system_role_id,
                employee_id,
                active,
                force_password_reset
            )
            VALUES(
                'admin',
                'hash',
                3,
                100,
                1,
                1
            )
            """
        )

        connection.commit()
        connection.close()

    # ==================================
    # REPOSITORY TESTS
    # ==================================

    def test_get_user_returns_user(self):

        user = self.repository.get_user(1)

        self.assertEqual(
            user.username,
            "admin"
        )

    def test_get_user_by_username_returns_user(self):

        user = self.repository.get_user_by_username(
            "admin"
        )

        self.assertEqual(
            user.userid,
            1
        )

    def test_create_user_persists_user(self):

        user = User(
            userid=None,
            username="testuser",
            password="hash",
            system_role_id=1,
            employee_id=200,
            active=1,
            force_password_reset=1
        )

        created_user = (
            self.repository.create_user(user)
        )

        self.assertEqual(
            created_user.username,
            "testuser"
        )

    def test_list_users_returns_active_users(self):

        users = self.repository.list_users()

        self.assertEqual(
            len(users),
            1
        )

    def test_update_role_updates_system_role(self):

        updated_user = (
            self.repository.update_role(
                1,
                2
            )
        )

        self.assertEqual(
            updated_user.system_role_id,
            2
        )

    def test_reset_password_updates_password_hash(self):

        updated_user = (
            self.repository.reset_password(
                1,
                "newhash"
            )
        )

        self.assertEqual(
            updated_user.password,
            "newhash"
        )

    def test_deactivate_user_sets_active_false(self):

        updated_user = (
            self.repository.deactivate_user(
                1
            )
        )

        self.assertFalse(
            updated_user.active
        )

    # ==================================
    # SERVICE TESTS
    # ==================================

    def test_create_user_requires_username(self):

        with self.assertRaises(
            ValidationError
        ):
            self.service.create_user(
                "",
                "hash",
                1,
                100
            )

    def test_create_user_requires_password(self):

        with self.assertRaises(
            ValidationError
        ):
            self.service.create_user(
                "newuser",
                "",
                1,
                100
            )

    def test_create_user_requires_employee_id(self):

        with self.assertRaises(
            ValidationError
        ):
            self.service.create_user(
                "newuser",
                "hash",
                1,
                None
            )

    def test_create_user_rejects_invalid_role(self):

        with self.assertRaises(
            ValidationError
        ):
            self.service.create_user(
                "newuser",
                "hash",
                99,
                100
            )

    def test_create_user_rejects_duplicate_username(self):

        with self.assertRaises(
            ValidationError
        ):
            self.service.create_user(
                "admin",
                "hash",
                1,
                100
            )

    def test_create_user_rejects_non_integer_employee_id(self):
        for bad in ("abc", "1", 0, -5, 1.5, True):
            with self.subTest(employee_id=bad):
                with self.assertRaises(ValidationError) as error:
                    self.service.create_user("newuser", 1, bad)
                self.assertEqual(error.exception.details[0]["field"], "employee_id")

    def test_create_user_rejects_unknown_employee(self):
        employees = Mock()
        employees.get_employee.side_effect = NotFoundError("Employee 999 was not found.")
        service = UserService(self.repository, employees)
        with self.assertRaises(ValidationError) as error:
            service.create_user("newuser", 1, 999)
        self.assertEqual(error.exception.details[0]["field"], "employee_id")
        self.assertIn("999", error.exception.details[0]["issue"])
        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM Users").fetchone()[0], 1
        )

    def test_create_user_rejects_inactive_employee(self):
        employees = Mock()
        employees.get_employee.return_value = SimpleNamespace(active=False)
        service = UserService(self.repository, employees)
        with self.assertRaises(ValidationError) as error:
            service.create_user("newuser", 1, 7)
        self.assertEqual(error.exception.details[0]["field"], "employee_id")
        self.assertIn("inactive", error.exception.details[0]["issue"].lower())

    def test_create_user_accepts_existing_active_employee(self):
        employees = Mock()
        employees.get_employee.return_value = SimpleNamespace(active=True)
        service = UserService(self.repository, employees)
        user, _ = service.create_user("newuser", 1, 7)
        self.assertEqual(user.employee_id, 7)
        employees.get_employee.assert_called_once_with(7)

    def test_create_user_rejects_employee_with_existing_user(self):
        for inactive in (False, True):
            with self.subTest(inactive=inactive):
                if inactive:
                    self.service.deactivate_user(1)
                with self.assertRaises(ValidationError) as error:
                    self.service.create_user("another", 1, 100)
                self.assertEqual(error.exception.details[0]["field"], "employee_id")
                self.assertIn("already", error.exception.details[0]["issue"].lower())
                self.assertEqual(
                    self.connection.execute("SELECT COUNT(*) FROM Users").fetchone()[0],
                    1,
                )

    def test_change_role_updates_role(self):

        updated_user = (
            self.service.change_role(
                1,
                2
            )
        )

        self.assertEqual(
            updated_user.system_role_id,
            2
        )

    def test_change_role_rejects_missing_user(self):

        with self.assertRaises(
            NotFoundError
        ):
            self.service.change_role(
                999,
                2
            )

    def test_deactivate_user_rejects_missing_user(self):

        with self.assertRaises(
            NotFoundError
        ):
            self.service.deactivate_user(
                999
            )

    def test_deactivate_user_rejects_already_inactive_user(self):

        self.service.deactivate_user(1)

        with self.assertRaises(
            InvalidStateError
        ):
            self.service.deactivate_user(1)


class UserRouteTests(RouteTestCase):
    def test_create_user_rejects_existing_employee_id(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "CREATE TABLE EmployeeQualifications "
                "(employee_id INTEGER, qualification_id INTEGER)"
            )
            connection.commit()
        finally:
            connection.close()
        self.sign_in_as_admin()
        token = self.csrf_token()
        for endpoint, kwargs in (
            ("/api/users/temporary", {
                "json": {"username": "newuser", "employee_id": 1, "system_role_id": 3},
            }),
            ("/api/users", {
                "data": {"username": "newuser", "employee_id": "1",
                         "system_role_id": "3", "password": PASSWORD},
            }),
        ):
            with self.subTest(endpoint=endpoint):
                response = self.client.post(
                    endpoint, headers={"X-CSRF-Token": token}, **kwargs
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json()["error"]["details"][0]["field"], "employee_id")

    def test_create_user_rejects_nonexistent_employee_id(self):
        self.sign_in_as_admin()
        token = self.csrf_token()
        for endpoint, kwargs in (
            ("/api/users/temporary", {
                "json": {"username": "ghost", "employee_id": 999, "system_role_id": 1},
            }),
            ("/api/users", {
                "data": {"username": "ghost", "employee_id": "999",
                         "system_role_id": "1", "password": PASSWORD},
            }),
        ):
            with self.subTest(endpoint=endpoint):
                response = self.client.post(
                    endpoint, headers={"X-CSRF-Token": token}, **kwargs
                )
                self.assertIn(response.status_code, (400, 404))
        connection = sqlite3.connect(self.database_path)
        try:
            count = connection.execute(
                "SELECT COUNT(*) FROM Users WHERE username = 'ghost'"
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertEqual(count, 0)

    def test_users_page_includes_hidden_inactive_users(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "CREATE TABLE EmployeeQualifications "
                "(employee_id INTEGER, qualification_id INTEGER)"
            )
            connection.execute("UPDATE Users SET active = 0 WHERE username = 'manager'")
            connection.commit()
        finally:
            connection.close()

        self.sign_in_as_admin()
        response = self.client.get("/users")
        self.assertEqual(response.status_code, 200)
        self.assertRegex(
            response.data,
            rb'<tr class="user-row emp-inactive" data-active="false" hidden>\s*'
            rb'<td>manager</td>',
        )
        self.assertRegex(
            response.data,
            rb'<tr class="user-row" data-active="true">\s*<td>admin</td>',
        )
        self.assertIn(b'<span class="emp-badge">Inactive</span>', response.data)
        self.assertIn(b'.emp-inactive td { color: #888; font-style: italic; }', response.data)
        self.assertIn(b'onclick="reactivateUser(1)"', response.data)
        self.assertIn(b'onclick="deactivateUser(2)"', response.data)

    def test_reactivate_user_preserves_account_and_rejects_unauthorized_requests(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("UPDATE Users SET active = 0 WHERE userid = 1")
            connection.commit()
        finally:
            connection.close()

        self.sign_in_as_admin()
        token = self.csrf_token()
        response = self.client.patch("/api/users/1", data={"active": "true"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"]["code"], "CSRF_FAILED")
        response = self.client.patch(
            "/api/users/1", data={"active": "true"}, headers={"X-CSRF-Token": token}
        )
        self.assertEqual(response.status_code, 200)

        connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute(
                "SELECT username, employee_id, system_role_id, active FROM Users WHERE userid = 1"
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(row, ("manager", 1, 2, 1))

        self.client.post("/logout", data={"csrf_token": token})
        self.sign_in()
        response = self.client.patch(
            "/api/users/1", data={"active": "true"},
            headers={"X-CSRF-Token": self.csrf_token()},
        )
        self.assertEqual(response.status_code, 403)

    def test_api_user_write_rejects_invalid_csrf_header(self):
        self.sign_in_as_admin()
        service = SimpleNamespace(
            auth_repo=Mock(),
            user_service=SimpleNamespace(create_user=Mock()),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.post(
                "/api/users",
                data={"username": "newuser", "password": PASSWORD,
                      "system_role_id": "1", "employee_id": "2"},
                headers={"X-CSRF-Token": "invalid"},
            )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"]["code"], "CSRF_FAILED")
        service.user_service.create_user.assert_not_called()

    def test_unauthenticated_api_user_write_is_401(self):
        response = self.client.post("/api/users", data={})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["error"]["code"], "UNAUTHENTICATED")

    def test_users_page_has_collapsed_create_user_settings(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "CREATE TABLE EmployeeQualifications "
                "(employee_id INTEGER, qualification_id INTEGER)"
            )
            connection.commit()
        finally:
            connection.close()

        self.sign_in_as_admin()
        response = self.client.get("/users")

        self.assertEqual(response.status_code, 200)
        self.assertRegex(
            response.data,
            rb'id="userSettingsButton"[\s\S]*?aria-controls="user-settings"'
            rb'[\s\S]*?aria-expanded="false"',
        )
        self.assertRegex(
            response.data,
            rb'<div id="user-settings" class="users-settings-panel" hidden>'
            rb'[\s\S]*?<form id="createUserForm">',
        )
        self.assertNotIn(b"Password Reset", response.data)
        self.assertNotIn(b"password reset", response.data)
        self.assertNotIn(b"force_password_reset", response.data)
        self.assertNotIn(b"forcePasswordReset", response.data)
        self.assertIn(b"Temporary Password:", response.data)
        self.assertIn(b'<dialog id="userCreatedDialog"', response.data)
        self.assertIn(b'userCreatedDialog.showModal()', response.data)
        self.assertIn(b'<span id="createdUsername"></span>', response.data)
        self.assertIn(b'<span id="temporaryPassword"></span>', response.data)
        self.assertIn(b'user-select: all', response.data)
        self.assertIn(b'id="copyTemporaryPassword"', response.data)
        self.assertIn(b'navigator.clipboard.writeText', response.data)
        self.assertIn(b'"/api/users/temporary"', response.data)
        self.assertIn(b'"X-CSRF-Token":', response.data)

    def test_users_page_employee_dropdown_lists_only_unassigned_employees(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "CREATE TABLE EmployeeQualifications "
                "(employee_id INTEGER, qualification_id INTEGER)"
            )
            connection.execute(
                "INSERT INTO Employees (role_id, first_name, last_name, hourly_rate) "
                "VALUES (1, 'Nina', 'Newhire', 15.0)"
            )
            connection.commit()
        finally:
            connection.close()

        self.sign_in_as_admin()
        response = self.client.get("/users")

        self.assertEqual(response.status_code, 200)
        self.assertRegex(response.data, rb'<select\s+id="employee_id"')
        self.assertIn(b"Nina Newhire (ID 2)", response.data)
        self.assertNotIn(b"Mara Manager (ID 1)", response.data)

    def test_get_users_requires_administrator(self):
        self.sign_in()
        response = self.client.get("/api/users")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"]["code"], "FORBIDDEN")

    def test_get_users_returns_user_summaries(self):
        self.sign_in_as_admin()
        users = [
            SimpleNamespace(userid=1, username="manager", system_role_id=2),
            SimpleNamespace(userid=2, username="admin", system_role_id=3),
        ]
        service = SimpleNamespace(user_service=SimpleNamespace(
            list_users=Mock(return_value=users)))
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.get("/api/users")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [
            {"userid": 1, "username": "manager", "system_role_id": 2},
            {"userid": 2, "username": "admin", "system_role_id": 3},
        ])

    def test_create_user_returns_created_user_id(self):
        self.sign_in_as_admin()
        auth_repo = Mock()
        created_user = SimpleNamespace(userid=9)
        user_service = SimpleNamespace(
            create_user=Mock(return_value=(created_user, None)),
        )
        service = SimpleNamespace(auth_repo=auth_repo, user_service=user_service)
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            csrf_token = self.csrf_token()
            response = self.client.post(
                "/api/users",
                data={
                    "username": "newuser",
                    "password": PASSWORD,
                    "system_role_id": "1",
                    "employee_id": "2",
                },
                headers={"X-CSRF-Token": csrf_token},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json(), {"userid": 9})
        kwargs = user_service.create_user.call_args.kwargs
        self.assertEqual(kwargs["username"], "newuser")
        self.assertEqual(kwargs["system_role_id"], 1)
        self.assertEqual(kwargs["employee_id"], 2)
        auth_repo.commit.assert_called_once()

    def test_create_user_with_temporary_password(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "INSERT INTO Employees (employee_id, role_id, first_name, last_name, hourly_rate) "
                "VALUES (10, 1, 'Test', 'Employee', 20)"
            )
            connection.execute(
                "CREATE TABLE EmployeeQualifications "
                "(employee_id INTEGER, qualification_id INTEGER)"
            )
            connection.commit()
        finally:
            connection.close()

        self.sign_in_as_admin()
        token = self.csrf_token()
        payload = {"username": "test1", "employee_id": 10, "system_role_id": 3}
        response = self.client.post(
            "/api/users/temporary",
            json=payload,
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        data = response.get_json()
        self.assertEqual(data["user"]["username"], "test1")
        self.assertEqual(data["user"]["employee_id"], 10)
        self.assertEqual(data["user"]["system_role_id"], 3)
        self.assertTrue(data["temporary_password"])

        connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute(
                "SELECT password, force_password_reset FROM Users WHERE username = ?",
                ("test1",),
            ).fetchone()
        finally:
            connection.close()
        self.assertTrue(check_password_hash(row[0], data["temporary_password"]))
        self.assertEqual(row[1], 1)

        duplicate = self.client.post(
            "/api/users/temporary",
            json=payload,
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("Username already exists", duplicate.get_json()["error"]["details"][0]["issue"])

        self.client.post("/logout", data={"csrf_token": token})
        login = self.client.post(
            "/login",
            data={
                "username": "test1",
                "password": data["temporary_password"],
                "csrf_token": self.csrf_token(),
            },
        )
        self.assertEqual(login.status_code, 302)
        current_user = self.client.get("/api/auth/me")
        self.assertEqual(current_user.status_code, 200)
        self.assertEqual(current_user.get_json()["username"], "test1")

    def test_temporary_user_creation_validates_employee_and_fields(self):
        self.sign_in_as_admin()
        token = self.csrf_token()
        headers = {"X-CSRF-Token": token}
        response = self.client.post(
            "/api/users/temporary",
            json={"username": "", "employee_id": True, "system_role_id": 4},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            {detail["field"] for detail in response.get_json()["error"]["details"]},
            {"username", "employee_id", "system_role_id"},
        )
        response = self.client.post(
            "/api/users/temporary",
            json={"username": "test1", "employee_id": 999, "system_role_id": 3},
            headers=headers,
        )
        self.assertEqual(response.status_code, 404)
        self.assertIn("Employee 999", response.get_json()["error"]["message"])

    def test_temporary_user_creation_requires_admin_and_csrf(self):
        payload = {"username": "test1", "employee_id": 1, "system_role_id": 3}
        self.assertEqual(self.client.post("/api/users/temporary", json=payload).status_code, 401)
        self.sign_in()
        token = self.csrf_token()
        self.assertEqual(
            self.client.post("/api/users/temporary", json=payload,
                             headers={"X-CSRF-Token": token}).status_code,
            403,
        )
        self.sign_in_as_admin()
        response = self.client.post("/api/users/temporary", json=payload)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"]["code"], "CSRF_FAILED")

    def test_create_user_reports_validation_error(self):
        self.sign_in_as_admin()
        repository = Mock()
        service = SimpleNamespace(
            auth_repo=repository,
            user_service=SimpleNamespace(
                create_user=Mock(side_effect=ValidationError([
                    {"field": "username", "issue": "Username is required."}
                ])),
            ),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.post(
                "/api/users",
                data=self.post_data({"username": "", "system_role_id": "1",
                                     "employee_id": "1", "password": PASSWORD}),
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"]["code"], "VALIDATION_ERROR")
        repository.rollback.assert_called_once()

    def test_update_user_reports_missing_user(self):
        self.sign_in_as_admin()
        repository = Mock()
        service = SimpleNamespace(
            auth_repo=repository,
            user_service=SimpleNamespace(get_user=Mock(return_value=None)),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.patch(
                "/api/users/99",
                data=self.post_data({"system_role_id": "2"}),
            )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"]["code"], "NOT_FOUND")
        repository.rollback.assert_called_once()

    def test_user_page_update_requests_deactivate_and_change_role(self):
        self.sign_in_as_admin()
        token = self.csrf_token()
        headers = {"X-CSRF-Token": token}

        role = self.client.patch(
            "/api/users/1", data={"system_role_id": "1"}, headers=headers
        )
        self.assertEqual(role.status_code, 200)

        deactivate = self.client.patch(
            "/api/users/1", data={"active": "false"}, headers=headers
        )
        self.assertEqual(deactivate.status_code, 200)

        connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute(
                "SELECT system_role_id, active FROM Users WHERE userid = 1"
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(row, (1, 0))

    def test_update_user_applies_role_and_false_active_status(self):
        self.sign_in_as_admin()
        existing_user = User(
            userid=1,
            username="manager",
            system_role_id=2,
            force_password_reset=False,
            password=PASSWORD_HASH,
            employee_id=1,
        )
        auth_repo = Mock()
        user_service = SimpleNamespace(
            get_user=Mock(return_value=existing_user),
            update_user=Mock(),
        )
        service = SimpleNamespace(auth_repo=auth_repo, user_service=user_service)
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.patch(
                "/api/users/1",
                data=self.post_data({
                    "system_role_id": "1",
                    "active": "false",
                }),
            )
        self.assertEqual(response.status_code, 200)
        updated_user = user_service.update_user.call_args.args[0]
        self.assertEqual(updated_user.system_role_id, 1)
        self.assertFalse(updated_user.active)
        auth_repo.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()