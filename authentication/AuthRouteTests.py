"""Tests for authentication pages and the /api/auth routes."""
import os
import sqlite3
import tempfile
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

from werkzeug.security import generate_password_hash

from app import app
from authentication.AuthRoutes import _parse_hourly_rate
from shared.exceptions import ValidationError
from user_management.User import User

PASSWORD = "pw12345"
PASSWORD_HASH = generate_password_hash(PASSWORD)

SCHEMA = """
CREATE TABLE Roles(
    role_id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_name TEXT NOT NULL UNIQUE,
    system_role_id INTEGER NOT NULL);
CREATE TABLE Employees(
    employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id INTEGER NOT NULL,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    hourly_rate REAL NOT NULL,
    max_hours_per_week INTEGER NOT NULL DEFAULT 40,
    preferred_hours_per_week INTEGER NOT NULL DEFAULT 32,
    active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE Users(
    userid INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    system_role_id INTEGER NOT NULL DEFAULT 0,
    employee_id INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    force_password_reset INTEGER NOT NULL DEFAULT 1);
INSERT INTO Roles (role_name, system_role_id) VALUES ('Manager', 2);
INSERT INTO Employees (role_id, first_name, last_name, hourly_rate)
    VALUES (1, 'Mara', 'Manager', 30.0);
"""


class RouteTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_directory.name, "routes.db")
        self.original_config = {
            "TESTING": app.config["TESTING"],
            "DATABASE": app.config["DATABASE"],
        }
        app.config.update(TESTING=True, DATABASE=self.database_path)
        connection = sqlite3.connect(self.database_path)
        connection.executescript(SCHEMA)
        connection.execute(
            "INSERT INTO Users (username, password, system_role_id, employee_id) "
            "VALUES (?, ?, ?, ?)",
            ("manager", PASSWORD_HASH, 2, 1),
        )
        connection.execute(
            "INSERT INTO Users (username, password, system_role_id, employee_id) "
            "VALUES (?, ?, ?, ?)",
            ("admin", PASSWORD_HASH, 3, 1),
        )
        connection.commit()
        connection.close()
        self.client = app.test_client()

    def tearDown(self):
        app.config.update(self.original_config)
        self.temp_directory.cleanup()

    def sign_in(self):
        token = self.csrf_token()
        response = self.client.post(
            "/login",
            data={"username": "manager", "password": PASSWORD,
                  "csrf_token": token},
        )
        self.assertEqual(response.status_code, 302)

    def csrf_token(self):
        self.client.get("/login")
        with self.client.session_transaction() as flask_session:
            return flask_session["csrf_token"]

    def sign_in_as_admin(self):
        token = self.csrf_token()
        response = self.client.post(
            "/login",
            data={"username": "admin", "password": PASSWORD,
                  "csrf_token": token},
        )
        self.assertEqual(response.status_code, 302)

    def post_data(self, data):
        return {**data, "csrf_token": self.csrf_token()}


class AuthRouteTests(RouteTestCase):
    def test_home_redirects_to_login_when_signed_out(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.startswith("/login"))

    def test_login_forms_include_csrf_token(self):
        response = self.client.get("/login")
        with self.client.session_transaction() as flask_session:
            token = flask_session["csrf_token"]
        self.assertIn(f'name="csrf_token" value="{token}"'.encode(),
                      response.data)

    def test_mutating_auth_routes_reject_missing_csrf_token(self):
        login_response = self.client.post(
            "/login", data={"username": "manager", "password": PASSWORD})
        self.assertEqual(login_response.status_code, 403)

        response = self.client.post(
            "/register",
            data={
                "username": "newuser",
                "password": PASSWORD,
                "first_name": "Ari",
                "last_name": "Employee",
                "job_title": "Manager",
                "level": "Manager",
                "hourly_rate": "20.00",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"security token", response.data)

    def test_registration_rejects_invalid_wages(self):
        csrf_token = self.csrf_token()
        registration = {
            "username": "newuser",
            "password": PASSWORD,
            "first_name": "Mara",
            "last_name": "Manager",
            "job_title": "Manager",
            "level": "Manager",
        }
        for wage in ("-1", "NaN", "Infinity", "-Infinity", "invalid", "12.345", ""):
            with self.subTest(wage=wage):
                response = self.client.post(
                    "/register",
                    data={**registration, "hourly_rate": wage,
                          "csrf_token": csrf_token},
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"Hourly wage", response.data)
                self.assertIn(b"registrationDialog.showModal()", response.data)

        connection = sqlite3.connect(self.database_path)
        try:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM Users").fetchone()[0], 2)
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM Employees").fetchone()[0], 1)
        finally:
            connection.close()

    def test_invalid_wage_raises_structured_validation_error(self):
        for wage in ("-1", "NaN", "invalid", "12.345"):
            with self.subTest(wage=wage):
                with self.assertRaises(ValidationError) as error:
                    _parse_hourly_rate(wage)
                self.assertEqual(error.exception.details[0]["field"], "hourly_rate")
                self.assertTrue(error.exception.details[0]["issue"])

    def test_registration_reports_wage_with_other_invalid_fields(self):
        response = self.client.post(
            "/register",
            data=self.post_data({"first_name": "Name1", "hourly_rate": "-1"}),
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Username is required.", response.data)
        self.assertIn(b"First name must not contain numbers.", response.data)
        self.assertIn(b"Hourly wage must be a valid number.", response.data)

    def test_registration_creates_employee_and_user(self):
        self.client.get("/login")
        registered_user = User(
            userid=3,
            username="newuser",
            system_role_id=2,
            force_password_reset=True,
            password=PASSWORD_HASH,
            employee_id=2,
        )
        employee_service = SimpleNamespace(
            get_role_by_name=Mock(return_value={"role_id": 1}),
            create_employee=Mock(return_value=SimpleNamespace(employee_id=2)),
        )
        auth_repo = Mock()
        service = SimpleNamespace(
            employee_service=employee_service,
            user_service=SimpleNamespace(
                get_user_by_username=Mock(return_value=None),
            ),
            auth_repo=auth_repo,
            register=Mock(return_value=registered_user),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.post(
                "/register",
                data=self.post_data({
                    "username": "newuser",
                    "password": PASSWORD,
                    "first_name": "Ari",
                    "last_name": "Employee",
                    "job_title": "Manager",
                    "level": "Manager",
                    "hourly_rate": "20.00",
                }),
            )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/dashboard")
        employee_service.create_employee.assert_called_once_with({
            "first_name": "Ari",
            "last_name": "Employee",
            "role_id": 1,
            "hourly_rate": 20.0,
        }, commit=False)
        service.register.assert_called_once()
        self.assertEqual(service.register.call_args.kwargs["system_role_id"], 2)
        auth_repo.commit.assert_called_once()

    def test_registration_rolls_back_role_and_employee_when_user_insert_fails(self):
        connection = sqlite3.connect(self.database_path)
        connection.execute(
            """
            CREATE TRIGGER reject_registration_user
            BEFORE INSERT ON Users
            WHEN NEW.username = 'newuser'
            BEGIN
                SELECT RAISE(ABORT, 'Simulated database error');
            END;
            """
        )
        connection.commit()
        connection.close()

        response = self.client.post(
            "/register",
            data=self.post_data({
                "username": "newuser",
                "password": PASSWORD,
                "first_name": "Ari",
                "last_name": "Employee",
                "job_title": "New Position",
                "level": "Manager",
                "hourly_rate": "20.00",
            }),
        )

        self.assertEqual(response.status_code, 400)
        connection = sqlite3.connect(self.database_path)
        try:
            counts = {
                table: connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]
                for table in ("Roles", "Employees", "Users")
            }
        finally:
            connection.close()
        self.assertEqual(counts, {"Roles": 1, "Employees": 1, "Users": 2})

    def test_disabled_user_login_shows_error(self):
        connection = sqlite3.connect(self.database_path)
        connection.execute("UPDATE Users SET active = 0 WHERE username = 'manager'")
        connection.commit()
        connection.close()

        response = self.client.post(
            "/login",
            data={"username": "manager", "password": PASSWORD,
                  "csrf_token": self.csrf_token()},
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"Account is disabled.", response.data)

    def test_current_user_api_returns_user(self):
        self.sign_in()
        response = self.client.get("/api/auth/me")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {
            "userid": 1, "username": "manager", "system_role_id": 2})

    def test_current_user_api_requires_authentication(self):
        response = self.client.get("/api/auth/me")
        self.assertEqual(response.status_code, 401)
        error = response.get_json()["error"]
        self.assertEqual(error["code"], "INVALID_CREDENTIALS")
        self.assertEqual(error["message"], "Please sign in.")
        self.assertTrue(error["request_id"])

    def test_current_user_api_rejects_missing_fields(self):
        self.sign_in()
        users = (
            SimpleNamespace(is_authenticated=True, username="manager", system_role_id=2),
            SimpleNamespace(is_authenticated=True, userid=1, system_role_id=2),
            SimpleNamespace(is_authenticated=True, userid=1, username="manager"),
        )
        for user in users:
            with self.subTest(user=user):
                with patch("authentication.AuthRoutes.current_user", user):
                    response = self.client.get("/api/auth/me")
                self.assertEqual(response.status_code, 401)
                error = response.get_json()["error"]
                self.assertEqual(error["code"], "INVALID_CREDENTIALS")
                self.assertEqual(error["message"], "User authentication missing fields")
                self.assertTrue(error["request_id"])

    def test_add_employee_returns_created_employee(self):
        self.sign_in()
        service = SimpleNamespace(
            auth_repo=Mock(),
            employee_service=SimpleNamespace(
                get_role_by_name=Mock(return_value=SimpleNamespace(role_id=1)),
                create_employee=Mock(return_value=SimpleNamespace(employee_id=2)),
            ),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.post(
                "/add_employee",
                data={
                    "first_name": "Ari",
                    "last_name": "Employee",
                    "role_name": "Manager",
                    "hourly_rate": "20.00",
                    "csrf_token": self.csrf_token(),
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json(), {"employee_id": 2})

    def test_add_employee_reports_missing_role(self):
        self.sign_in()
        service = SimpleNamespace(
            auth_repo=Mock(),
            employee_service=SimpleNamespace(
                get_role_by_name=Mock(return_value=None),
                create_employee=Mock(),
            ),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.post(
                "/add_employee",
                data={
                    "first_name": "Ari",
                    "last_name": "Employee",
                    "role_name": "Unknown",
                    "hourly_rate": "20.00",
                    "csrf_token": self.csrf_token(),
                },
            )

        self.assertEqual(response.status_code, 404)
        error = response.get_json()["error"]
        self.assertEqual(error["code"], "NOT_FOUND")
        self.assertEqual(error["message"], "Role Unknown was not found.")

    def test_add_employee_reports_validation_errors(self):
        self.sign_in()
        service = SimpleNamespace(
            auth_repo=Mock(),
            employee_service=SimpleNamespace(
                get_role_by_name=Mock(return_value=SimpleNamespace(role_id=1)),
                create_employee=Mock(
                    side_effect=ValidationError([{
                        "field": "hourly_rate",
                        "issue": "Hourly rate must be a number.",
                    }]),
                ),
            ),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.post(
                "/add_employee",
                data={
                    "first_name": "Ari",
                    "last_name": "Employee",
                    "role_name": "Manager",
                    "hourly_rate": "not-a-number",
                    "csrf_token": self.csrf_token(),
                },
            )

        self.assertEqual(response.status_code, 400)
        error = response.get_json()["error"]
        self.assertEqual(error["code"], "VALIDATION_ERROR")
        self.assertEqual(error["details"][0]["field"], "hourly_rate")

    def test_logout_requires_post_and_clears_session(self):
        self.sign_in()
        self.assertEqual(self.client.get("/logout").status_code, 405)
        response = self.client.post(
            "/logout", data={"csrf_token": self.csrf_token()})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/login")
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_add_employee_rejects_invalid_csrf(self):
        self.sign_in()
        service = SimpleNamespace(
            auth_repo=Mock(),
            employee_service=SimpleNamespace(
                get_role_by_name=Mock(),
                create_employee=Mock(),
            ),
        )
        with patch(
            "authentication.AuthRoutes.auth_service",
            return_value=nullcontext(service),
        ):
            response = self.client.post(
                "/add_employee",
                data={"role_name": "Manager"},
            )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(service.employee_service.get_role_by_name.call_count, 0)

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
