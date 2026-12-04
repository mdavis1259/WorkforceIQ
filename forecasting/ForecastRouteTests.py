"""Tests for forecast routes and the /api/forecasts endpoints.

Run all tests from the project folder with:
    python -m unittest discover -s . -p "*RouteTests.py" -v
"""
import os
import sqlite3
import tempfile
import unittest

from werkzeug.security import generate_password_hash

from app import app

PASSWORD = "pw12345"
PASSWORD_HASH = generate_password_hash(PASSWORD)
TOKEN = "test-csrf-token"

SCHEMA = """
CREATE TABLE SystemRoles(
    system_role_id INTEGER PRIMARY KEY,
    role_name TEXT NOT NULL UNIQUE,
    description TEXT);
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
CREATE TABLE DemandHistory(
    demand_id INTEGER PRIMARY KEY AUTOINCREMENT,
    demand_date TEXT NOT NULL,
    sales_amount REAL NOT NULL);
CREATE TABLE Forecasts(
    forecast_id INTEGER PRIMARY KEY AUTOINCREMENT,
    forecast_date TEXT NOT NULL UNIQUE,
    projected_sales REAL NOT NULL,
    projected_sales_low REAL NOT NULL,
    projected_sales_high REAL NOT NULL,
    required_labor_hours REAL,
    labor_budget REAL NOT NULL,
    labor_percent REAL NOT NULL DEFAULT 18.0,
    uncertainty REAL NOT NULL DEFAULT 1.0,
    status TEXT NOT NULL DEFAULT 'Draft');

INSERT INTO SystemRoles VALUES
    (0, 'Unregistered', ''), (1, 'Associate', ''),
    (2, 'Manager', ''), (3, 'Administrator', '');
INSERT INTO Roles (role_name, system_role_id) VALUES ('Manager', 2);
INSERT INTO Employees (role_id, first_name, last_name, hourly_rate)
    VALUES (1, 'Mara', 'Manager', 30.0);
INSERT INTO Users (username, password, system_role_id, employee_id,
                   force_password_reset)
    VALUES ('manager', '<PASSWORD_HASH>', 2, 1, 0);
"""


class RouteTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_directory.name, "routes.db")
        app.config.update(TESTING=True, DATABASE=self.database_path)

        connection = sqlite3.connect(self.database_path)
        connection.executescript(SCHEMA.replace("<PASSWORD_HASH>", PASSWORD_HASH))
        connection.commit()
        connection.close()

        self.client = app.test_client()
        self.headers = {"X-CSRF-Token": TOKEN}

    def tearDown(self):
        app.config["TESTING"] = False
        app.config["DATABASE"] = os.path.join("database", "workforce.db")
        self.temp_directory.cleanup()

    def sign_in(self, username):
        with self.client.session_transaction() as flask_session:
            flask_session["csrf_token"] = TOKEN
        response = self.client.post(
            "/login",
            data={"username": username, "password": PASSWORD,
                  "csrf_token": TOKEN},
        )
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as flask_session:
            flask_session["csrf_token"] = TOKEN


class ForecastApiTests(RouteTestCase):
    def test_generate_forecast_api_returns_validation_errors(self):
        self.sign_in("manager")

        invalid_requests = (
            ({"horizon_days": 29}, "horizon_days"),
            ({"sales_per_labor_hour_goal": 0}, "sales_per_labor_hour_goal"),
            ({"start_date": "not a date"}, "start_date"),
        )
        for values, expected_field in invalid_requests:
            with self.subTest(field=expected_field):
                response = self.client.post(
                    "/api/forecasts/generate",
                    json=values,
                    headers=self.headers
                )

                self.assertEqual(response.status_code, 400)
                error = response.get_json()["error"]
                self.assertEqual(error["code"], "VALIDATION_ERROR")
                self.assertEqual(error["details"][0]["field"], expected_field)
                self.assertTrue(error["details"][0]["issue"])


if __name__ == "__main__":
    unittest.main()
