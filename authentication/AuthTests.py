"""Tests for authentication route responses."""

import os
import sqlite3
import tempfile
import unittest
from werkzeug.security import generate_password_hash

from app import app
from authentication.AuthRoutes import limiter


PASSWORD = "password"

SCHEMA = """
CREATE TABLE Users(
    userid INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    system_role_id INTEGER NOT NULL DEFAULT 0,
    employee_id INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    force_password_reset INTEGER NOT NULL DEFAULT 1
);
"""


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(
            self.temp_directory.name,
            "auth.db",
        )
        self.original_config = {
            "TESTING": app.config.get("TESTING", False),
            "DATABASE": app.config.get("DATABASE"),
        }

        app.config.update(TESTING=True, DATABASE=self.database_path)
        self.create_test_database()
        self.app_context = app.app_context()
        self.app_context.push()
        self.client = app.test_client()
        limiter.reset()

    def tearDown(self):
        limiter.reset()
        self.app_context.pop()
        app.config.update(self.original_config)
        self.temp_directory.cleanup()

    def create_test_database(self):
        connection = sqlite3.connect(self.database_path)
        connection.executescript(SCHEMA)
        connection.execute(
            """
            INSERT INTO Users(
                userid,
                username,
                password,
                system_role_id,
                employee_id,
                active,
                force_password_reset
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                1,
                "test",
                generate_password_hash(PASSWORD),
                1,
                1,
                1,
                0,
            ),
        )
        connection.commit()
        connection.close()

    def login(self):
        return self.client.post(
            "/login",
            data={"username": "test", "password": PASSWORD},
        )

    def test_legitimate_login_redirects(self):
        response = self.login()

        self.assertEqual(response.status_code, 302)

    def test_missing_username_returns_400(self):
        response = self.client.post(
            "/login",
            data={"password": "password"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Username and password are required", response.data)

    def test_missing_password_returns_400(self):
        response = self.client.post(
            "/login",
            data={"username": "test"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Username and password are required", response.data)

    def test_wrong_username_returns_401_with_same_message(self):
        response = self.client.post(
            "/login",
            data={"username": "unknown", "password": "wrong"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn(b"Invalid username or password.", response.data)

    def test_wrong_password_returns_401_with_same_message(self):
        response = self.client.post(
            "/login",
            data={"username": "test", "password": "wrong"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn(b"Invalid username or password.", response.data)

    def test_disabled_account_returns_403(self):
        connection = sqlite3.connect(self.database_path)
        connection.execute(
            """
            INSERT INTO Users(
                userid,
                username,
                password,
                system_role_id,
                employee_id,
                active,
                force_password_reset
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                2,
                "disabled",
                generate_password_hash(PASSWORD),
                1,
                1,
                0,
                0,
            ),
        )
        connection.commit()
        connection.close()

        response = self.client.post(
            "/login",
            data={"username": "disabled", "password": PASSWORD},
        )

        self.assertEqual(response.status_code, 403)
        self.assertIn(b"Account is disabled.", response.data)

    def test_five_failed_attempts_lock_login_for_15_minutes(self):
        responses = [
            self.client.post(
                "/login",
                data={"username": "test", "password": "wrong"},
            )
            for _ in range(6)
        ]

        self.assertEqual(
            [response.status_code for response in responses[:5]],
            [401] * 5,
        )
        self.assertEqual(responses[5].status_code, 429)
        self.assertIn(
            b"Too many attempts, try again in 15 minutes",
            responses[5].data,
        )


if __name__ == "__main__":
    unittest.main()
