import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash



import app as app_module
from app import app

# To run:
# Navigate to the project root directory and run:
# python -m unittest discover -s tests -p "test_*.py"


class WorkforceIQTestCase(unittest.TestCase):
    def setUp(self):
        # Makes temp directory, gets path to it
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_directory.name, "testing.db")

        # Set app to testing mode, and override the database path to the temp database
        app.config.update(TESTING=True, DATABASE=self.database_path)
        self.create_test_database()
        self.client = app.test_client()

    def tearDown(self):
        # Ends testing mode, resets database path to default, and cleans up temp directory
        app.config["TESTING"] = False
        app.config["DATABASE"] = os.path.join("database", "workforce.db")
        self.temp_directory.cleanup()

    def create_test_database(self):
        """Builds the same tables as database/init_db.py, with sample rows."""
        connection = sqlite3.connect(self.database_path)

        connection.executescript("""
            CREATE TABLE SystemRoles(
                system_role_id INTEGER PRIMARY KEY AUTOINCREMENT,
                role_name TEXT NOT NULL UNIQUE,
                description TEXT
            );

            CREATE TABLE Roles(
                role_id INTEGER PRIMARY KEY AUTOINCREMENT,
                role_name TEXT NOT NULL UNIQUE,
                system_role_id INTEGER NOT NULL,
                FOREIGN KEY (system_role_id) REFERENCES SystemRoles(system_role_id)
            );

            CREATE TABLE Employees(
                employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
                role_id INTEGER NOT NULL,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                hourly_rate REAL NOT NULL,
                max_hours_per_week INTEGER NOT NULL DEFAULT 40,
                preferred_hours_per_week INTEGER NOT NULL DEFAULT 32,
                active INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (role_id) REFERENCES Roles(role_id)
            );

            CREATE TABLE Qualifications(
                qualification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                qualification_name TEXT NOT NULL UNIQUE
            );

            CREATE TABLE EmployeeQualifications(
                employee_id INTEGER NOT NULL,
                qualification_id INTEGER NOT NULL,
                PRIMARY KEY (employee_id, qualification_id),
                FOREIGN KEY (employee_id) REFERENCES Employees(employee_id),
                FOREIGN KEY (qualification_id) REFERENCES Qualifications(qualification_id)
            );

            CREATE TABLE Users(
                userid INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                system_role_id INTEGER NOT NULL DEFAULT 0,
                employee_id INTEGER NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                force_password_reset INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (system_role_id) REFERENCES SystemRoles(system_role_id),
                FOREIGN KEY (employee_id) REFERENCES Employees(employee_id)
            );

            CREATE TABLE DemandHistory(
                demand_id INTEGER PRIMARY KEY AUTOINCREMENT,
                demand_date TEXT NOT NULL,
                sales_amount REAL NOT NULL
            );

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
                status TEXT NOT NULL DEFAULT 'Draft'
            );

            CREATE TABLE Shifts(
                shift_id INTEGER PRIMARY KEY AUTOINCREMENT,
                shift_name TEXT NOT NULL,
                start_time TIME NOT NULL,
                end_time TIME NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE EmployeeAvailability(
                employee_availability_id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                shift_id INTEGER NOT NULL,
                availability INTEGER NOT NULL DEFAULT 2,
                FOREIGN KEY (employee_id) REFERENCES Employees(employee_id),
                FOREIGN KEY (shift_id) REFERENCES Shifts(shift_id)
            );
        """)

        connection.executemany(
            "INSERT INTO SystemRoles(system_role_id, role_name, description) VALUES (?, ?, ?)",
            [
                (0, "Unregistered", "No access"),
                (1, "Associate", "Limited access"),
                (2, "Manager", "Can manage employees"),
                (3, "Administrator", "Full access"),
            ],
        )
        connection.executemany(
            "INSERT INTO Roles(role_name, system_role_id) VALUES (?, ?)",
            [("Manager", 2), ("Associate", 1)],
        )
        connection.executemany(
            "INSERT INTO Employees(role_id, first_name, last_name, hourly_rate) VALUES (?, ?, ?, ?)",
            [
                (1, "Alice", "Example", 30.0),
                (2, "Bob", "Example", 20.0),
                (2, "Carol", "Example", 22.5),
            ],
        )

        demand_history = []

        for i in range(56):
            demand_history.append((f"2026-09-{(i % 30) + 1:02d}", 4500 + (i * 10)))

        connection.executemany(
        """
        INSERT INTO DemandHistory
        (demand_date, sales_amount)
        VALUES (?, ?)
        """, demand_history
    )

        # The "test" login belongs to Bob (an Associate)
        connection.execute(
            "INSERT INTO Users(username, password, system_role_id, employee_id) VALUES (?, ?, ?, ?)",
            ("test", generate_password_hash("password123"), 1, 2),
        )
        connection.execute(
            "INSERT INTO Shifts(shift_name, start_time, end_time) VALUES (?, ?, ?)",
            ("Test Shift", "2026-11-10T08:00:00", "2026-11-10T12:00:00"),
        )
        connection.execute(
            "INSERT INTO EmployeeAvailability(employee_id, shift_id, availability) VALUES (?, ?, ?)",
            (2, 1, 1),
        )

        connection.commit()
        connection.close()

    def login_as_test_user(self):
        csrf_token = self.get_csrf_token()
        return self.client.post(
            "/login",
            data={"username": "test", "password": "password123",
                  "csrf_token": csrf_token},
            follow_redirects=False,
        )

    def get_csrf_token(self):
        self.client.get("/login")
        with self.client.session_transaction() as session:
            return session["csrf_token"]

    def set_test_user_role(self, system_role_id):
        connection = sqlite3.connect(self.database_path)
        connection.execute(
            "UPDATE Users SET system_role_id = ? WHERE username = ?",
            (system_role_id, "test"),
        )
        connection.commit()
        connection.close()

    # Tests (run after setUp and before tearDown)

    # Checks get_db_connection returns a connection to the correct database
    def test_get_db_connection_returns_correct_database(self):
        expected_connection = sqlite3.connect(self.database_path)
        expected_cursor = expected_connection.cursor()
        expected_cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='Users'"
        )
        expected_result = expected_cursor.fetchone()
        expected_connection.close()

        with app.app_context():
            actual_connection = app_module.get_db_connection()
        actual_cursor = actual_connection.cursor()
        actual_cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='Users'"
        )
        actual_result = actual_cursor.fetchone()
        actual_connection.close()

        self.assertEqual(expected_result[0], actual_result["name"])

    def test_forecast_module_generates_14_day_forecast(self):

        from database.connection import get_db_connection
        from forecasting.ForecastRepository import ForecastRepository
        from forecasting.ForecastService import ForecastService

        with app.app_context():
            connection = app_module.get_db_connection()

        try:
            repository = ForecastRepository(connection)
            service = ForecastService(repository)

            forecasts = service.generate_draft_forecast()

            self.assertEqual(len(forecasts), 14)

        finally:
            connection.close()

    # Check that the login page loads successfully
    def test_login_page_loads(self):
        response = self.client.get("/login")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Login", response.data)

    # Check that the test profile can log in successfully
    def test_test_profile_can_log_in(self):
        response = self.login_as_test_user()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/dashboard")

    # Check that invalid credentials are rejected
    def test_invalid_credentials_are_rejected(self):
        response = self.client.post(
            "/login",
            data={"username": "test", "password": "incorrect",
                  "csrf_token": self.get_csrf_token()},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn(b"Invalid username or password.", response.data)

    # Check that pages other than login/register send signed-out users to /login
    def test_pages_require_login(self):
        for path in ("/dashboard", "/employees", "/forecast", "/ai"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 302, msg=path)
            self.assertIn("/login", response.location, msg=path)

    def register_data(self, **overrides):
        data = {
            "employee_id": "3",          # Carol Example, no account yet
            "last_name": "Example",
            "username": "newuser",
            "password": "password123",
            "csrf_token": self.get_csrf_token(),
        }
        data.update(overrides)
        return data

    def count_rows(self, table):
        connection = sqlite3.connect(self.database_path)
        try:
            return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        finally:
            connection.close()

    def test_registration_creates_account_for_existing_employee(self):
        employees_before = self.count_rows("Employees")

        response = self.client.post("/register", data=self.register_data())

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/dashboard")

        connection = sqlite3.connect(self.database_path)
        user = connection.execute(
            "SELECT system_role_id, employee_id FROM Users WHERE username = ?",
            ("newuser",),
        ).fetchone()
        connection.close()

        # Role comes from Carol's employee record (Associate = 1)
        self.assertEqual(user, (1, 3))
        # No employee record is created by registering
        self.assertEqual(self.count_rows("Employees"), employees_before)

    def test_registration_ignores_role_and_wage_fields(self):
        response = self.client.post(
            "/register",
            data=self.register_data(level="Administrator", hourly_rate="100.00",
                                    job_title="Owner"),
        )

        self.assertEqual(response.status_code, 302)
        connection = sqlite3.connect(self.database_path)
        role = connection.execute(
            "SELECT system_role_id FROM Users WHERE username = 'newuser'"
        ).fetchone()[0]
        rate = connection.execute(
            "SELECT hourly_rate FROM Employees WHERE employee_id = 3"
        ).fetchone()[0]
        connection.close()
        self.assertEqual(role, 1)
        self.assertEqual(rate, 22.5)

    def test_registration_rejects_unknown_employee_id(self):
        users_before = self.count_rows("Users")

        response = self.client.post("/register", data=self.register_data(employee_id="999"))

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"could not match that employee ID", response.data)
        self.assertEqual(self.count_rows("Users"), users_before)

    def test_registration_rejects_wrong_last_name(self):
        users_before = self.count_rows("Users")

        response = self.client.post("/register", data=self.register_data(last_name="Nobody"))

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"could not match that employee ID", response.data)
        self.assertEqual(self.count_rows("Users"), users_before)

    def test_registration_rejects_employee_who_already_has_account(self):
        users_before = self.count_rows("Users")

        # Bob (employee 2) already owns the "test" login.
        response = self.client.post("/register", data=self.register_data(employee_id="2"))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.count_rows("Users"), users_before)

    def test_registration_rejects_inactive_employee(self):
        connection = sqlite3.connect(self.database_path)
        connection.execute("UPDATE Employees SET active = 0 WHERE employee_id = 3")
        connection.commit()
        connection.close()
        users_before = self.count_rows("Users")

        response = self.client.post("/register", data=self.register_data())

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.count_rows("Users"), users_before)

    def test_registration_rejects_missing_fields(self):
        response = self.client.post(
            "/register",
            data=self.register_data(employee_id="", last_name="", username="", password=""),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Employee ID is required.", response.data)
        self.assertIn(b"Last name is required.", response.data)
        self.assertIn(b"Username is required.", response.data)
        self.assertIn(b"Password is required.", response.data)

    def test_registration_rejects_non_numeric_employee_id(self):
        for bad in ("abc", "-3", "0", "1.5"):
            with self.subTest(employee_id=bad):
                response = self.client.post(
                    "/register", data=self.register_data(employee_id=bad))
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"Employee ID must be a positive whole number.", response.data)

    def test_registration_rejects_duplicate_username(self):
        users_before = self.count_rows("Users")

        response = self.client.post(
            "/register",
            data=self.register_data(username="test"),  # already exists
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Username already exists.", response.data)
        self.assertEqual(self.count_rows("Users"), users_before)

    def test_forecast_page_loads_for_authenticated_manager(self):
        """
        Verify that the forecast page renders
        for authenticated managers.
        """

        self.login_as_test_user()
        self.set_test_user_role(2)

        response = self.client.get("/forecast")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            b"Two-Week Staffing Forecast",
            response.data
        )

    def test_associate_cannot_access_forecast_page(self):

        self.login_as_test_user()
        self.set_test_user_role(1)

        response = self.client.get("/forecast")

        self.assertEqual(response.status_code, 403)

    def test_forecast_page_contains_labor_budget(self):
        """
        Verify that labor budget information
        is displayed on the forecast page.
        """

        self.login_as_test_user()
        self.set_test_user_role(2)

        self.client.get("/forecast")

        with self.client.session_transaction() as sess:
            token = sess["csrf_token"]

        response = self.client.post("/forecast",
            data={"week_start": "2026-11-16", "csrf_token": token},
            follow_redirects=True
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            b"Projected Labor Budget",
            response.data
        )

    def test_generate_forecast_api(self):
        self.login_as_test_user()
        self.set_test_user_role(2) # Manager

        with self.client.session_transaction() as sess:
            sess["csrf_token"] = "test-token"

        response = self.client.post(
            "/api/forecasts/generate",
            json={
                "horizon_days": 14,
                "sales_per_labor_hour_goal": 55.0,
                "labor_target_percent": 18.0
            },
            headers={ "X-CSRF-Token": "test-token" }
        )

        self.assertEqual(response.status_code, 201)

        data = response.get_json()

        self.assertEqual(len(data), 14)

    def test_get_forecasts_api(self):
        self.login_as_test_user()
        self.set_test_user_role(2)

        with self.client.session_transaction() as sess:
            sess["csrf_token"] = "test-token"

        self.client.post(
            "/api/forecasts/generate",
            json={
                "horizon_days": 14,
                "sales_per_labor_hour_goal": 55.0,
                "labor_target_percent": 18.0
            },
            headers={ "X-CSRF-Token": "test-token"}
        )

        response = self.client.get("/api/forecasts?from=2026-11-01&to=2026-12-31")

        self.assertEqual(response.status_code, 200)

        data = response.get_json()

        self.assertGreater(len(data), 0)
    
if __name__ == "__main__":
    unittest.main()