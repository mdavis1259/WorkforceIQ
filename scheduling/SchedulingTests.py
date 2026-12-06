import datetime
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from availability.AvailabilityService import AvailabilityService
from availability.AvailabilityRepository import AvailabilityRepository
from assistant.BudgetReader import build_default_budget
from assistant.RuleValidator import RuleValidator
from werkzeug.security import generate_password_hash

from app import app

from employee_management.EmployeeRepository import EmployeeRepository
from employee_management.EmployeeService import EmployeeService

from scheduling.SchedulingRepository import (
    SchedulingRepository
)

from scheduling.SchedulingService import (
    SchedulingService
)
from scheduling.SchedulingRoutes import _build_scheduling_service

from shared.exceptions import RuleViolationError, ValidationError

class SchedulingTests(unittest.TestCase):

    def setUp(self):

        self.temp_directory = tempfile.TemporaryDirectory()

        self.database_path = os.path.join(
            self.temp_directory.name,
            "scheduling.db"
        )

        self.original_config = {
            "TESTING": app.config.get("TESTING", False),
            "DATABASE": app.config.get("DATABASE")
        }

        app.config.update(
            TESTING=True,
            DATABASE=self.database_path
        )

        self.create_test_database()

        self.app_context = app.app_context()
        self.app_context.push()

        self.client = app.test_client()

    def tearDown(self):

        self.app_context.pop()

        app.config.update(
            self.original_config
        )

        self.temp_directory.cleanup()

    def create_test_database(self):

        conn = sqlite3.connect(
            self.database_path
        )

        conn.executescript(
            """
            CREATE TABLE Roles(
                role_id INTEGER PRIMARY KEY,
                role_name TEXT NOT NULL,
                system_role_id INTEGER NOT NULL
            );

            CREATE TABLE Employees(
                employee_id INTEGER PRIMARY KEY,
                role_id INTEGER NOT NULL,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                hourly_rate REAL NOT NULL,
                max_hours_per_week INTEGER NOT NULL DEFAULT 40,
                preferred_hours_per_week INTEGER NOT NULL DEFAULT 32,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE Users(
                userid INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                password TEXT NOT NULL,
                system_role_id INTEGER NOT NULL,
                employee_id INTEGER NOT NULL
            );

            CREATE TABLE Workdays(
                workday_id INTEGER PRIMARY KEY,
                day_name TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE Shifts(
                shift_id INTEGER PRIMARY KEY AUTOINCREMENT,
                shift_name TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL
            );

            CREATE TABLE EmployeeAvailability(
                employee_availability_id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                shift_id INTEGER NOT NULL,
                workday_id INTEGER NOT NULL,
                availability INTEGER NOT NULL DEFAULT 2,
                FOREIGN KEY (employee_id) REFERENCES Employees(employee_id),
                FOREIGN KEY (shift_id) REFERENCES Shifts(shift_id),
                FOREIGN KEY (workday_id) REFERENCES Workdays(workday_id),
                CHECK (availability IN (0, 1, 2))
            );

            CREATE TABLE StaffingRequirements(
                requirement_id INTEGER PRIMARY KEY AUTOINCREMENT,
                workday_id INTEGER NOT NULL,
                shift_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                required_count INTEGER NOT NULL
            );

            CREATE TABLE Schedules(
                schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                week_start TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Draft'
            );

            CREATE TABLE ShiftAssignments(
                assignment_id INTEGER PRIMARY KEY AUTOINCREMENT,

                schedule_id INTEGER NOT NULL,
                employee_id INTEGER NOT NULL,
                employee_name TEXT,
                role_id INTEGER NOT NULL,
                role_name TEXT,
                shift_id INTEGER NOT NULL,

                schedule_date TEXT NOT NULL,
                hours REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS EmployeeQualifications(
                employee_id INTEGER NOT NULL,
                qualification_id INTEGER NOT NULL,
                PRIMARY KEY (employee_id, qualification_id),
                CONSTRAINT fk_eq_employee
                FOREIGN KEY (employee_id) REFERENCES Employees(employee_id),
                CONSTRAINT fk_eq_qualification
                FOREIGN KEY (qualification_id) REFERENCES Qualifications(qualification_id)
            );

            CREATE TABLE TimeOffRequests(
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                FOREIGN KEY (employee_id) REFERENCES Employees(employee_id)
            );
            """
        )

        conn.executemany(
            """
            INSERT INTO EmployeeQualifications (employee_id, qualification_id) 
            VALUES (?, ?)""",
            [
                (1, 1), (1, 2),
                (2, 1), (2, 2), (2, 3), (2, 4),
                (3, 5)
            ]
        )

        conn.executemany(
            """
            INSERT INTO Workdays
            VALUES (?, ?, ?)
            """,
            [
                (1, "Monday", 1),
                (2, "Tuesday", 1),
                (3, "Wednesday", 1),
                (4, "Thursday", 1),
                (5, "Friday", 1)
            ]
        )

        conn.executemany(
            """
            INSERT INTO Roles
            VALUES (?, ?, ?)
            """,
            [
                (1, "Associate", 1),
                (2, "Manager", 2)
            ]
        )

        conn.executemany(
            """
            INSERT INTO Employees
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (101, 1, "April", "Example", 20.0, 40, 32, 1)
            ]
        )

        conn.executemany(
            """
            INSERT INTO Users
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    1,
                    "manager",
                    generate_password_hash(
                        "password"
                    ),
                    2,
                    101
                )
            ]
        )

        conn.execute(
            """
            INSERT INTO Shifts(
                shift_id,
                shift_name,
                start_time,
                end_time
            )
            VALUES (
                1,
                'Morning Shift',
                '08:00',
                '16:00'
            )
            """
        )

        conn.execute(
            """
            INSERT INTO EmployeeAvailability(employee_id, shift_id, workday_id, availability)
            VALUES (101, 1, 1, 1)
            """
        )

        conn.commit()
        conn.close()

    def test_scheduling_route_service_builder_wires_availability(self):
        service, conn = _build_scheduling_service()
        try:
            self.assertIs(
                service.availability_service.employee_service,
                service.employee_service,
            )
            self.assertTrue(service.availability_service.is_available(101, "2026-11-09", 1))
        finally:
            conn.close()

    def test_assistant_budget_uses_saved_schedule_and_workbench_totals(self):
        reader = build_default_budget()
        self.assertIsNone(reader.weekly_budget("2026-11-09"))
        self.assertEqual(self.read_rows("SELECT COUNT(*) FROM Schedules"), [(0,)])

        conn = sqlite3.connect(self.database_path)
        try:
            conn.executescript("""
                CREATE TABLE Forecasts (
                    forecast_id INTEGER PRIMARY KEY,
                    forecast_date TEXT NOT NULL,
                    projected_sales REAL NOT NULL,
                    projected_sales_low REAL NOT NULL,
                    projected_sales_high REAL NOT NULL,
                    required_labor_hours REAL NOT NULL,
                    labor_budget REAL NOT NULL,
                    labor_percent REAL NOT NULL,
                    uncertainty REAL NOT NULL,
                    status TEXT NOT NULL
                );
                INSERT INTO Forecasts VALUES
                    (1, '2026-11-09', 1000, 900, 1100, 20, 160.4, 18, 1, 'Approved'),
                    (2, '2026-11-10', 1000, 900, 1100, 20, 50.2, 18, 1, 'Draft');
                INSERT INTO Schedules VALUES (1, '2026-11-09', 'Draft');
                INSERT INTO ShiftAssignments VALUES
                    (1, 1, 101, 'April Example', 1, 'Associate', 1, '2026-11-09', 8),
                    (2, 1, 101, 'April Example', 1, 'Associate', 1, '2026-11-10', 3);
            """)
            conn.commit()
        finally:
            conn.close()

        service, conn = _build_scheduling_service()
        try:
            assignments = service.get_shift_assignments(1)
            workbench_cost = service.get_projected_labor_cost(assignments)
            workbench_budget = service.forecasting_service.get_forecast_summary(
                "2026-11-09", "2026-11-15")["labor_budget"]
        finally:
            conn.close()
        result = reader.weekly_budget("2026-11-11")
        self.assertEqual(result["projected_labor_cost"], workbench_cost)
        self.assertEqual(result["labor_budget"], workbench_budget)
        self.assertEqual(result["projected_labor_cost"], 220)
        self.assertEqual(result["labor_budget"], 211)
        self.assertFalse(result["within_budget"])
        self.assertTrue(result["draft_forecast"])
        self.assertTrue(RuleValidator(None).validate_budget(result)["passed"])
        self.assertEqual(self.read_rows("SELECT COUNT(*) FROM Schedules"), [(1,)])

    def get_service(self):

        conn = sqlite3.connect(
            self.database_path
        )

        conn.row_factory = sqlite3.Row

        repository = SchedulingRepository(
            conn
        )

        employee_service = EmployeeService(
            EmployeeRepository(conn)
        )

        availability_service = AvailabilityService(
            AvailabilityRepository(conn), employee_service
        )

        forecasting_service = None

        service = SchedulingService(
            repository, employee_service, forecasting_service, availability_service
        )

        return service, conn

    def read_rows(
        self,
        query,
        parameters=()
    ):

        conn = sqlite3.connect(
            self.database_path
        )

        rows = conn.execute(
            query,
            parameters
        ).fetchall()

        conn.close()

        return rows

    # ==================================
    # STAFFING REQUIREMENTS
    # ==================================

    def test_create_staffing_requirement(self):

        service, conn = self.get_service()

        try:

            service.create_staffing_requirement(
                1,
                1,
                1,
                5
            )

        finally:

            conn.close()

        self.assertEqual(
            self.read_rows(
                """
                SELECT required_count
                FROM StaffingRequirements
                """
            ),
            [(5,)]
        )

    def test_duplicate_staffing_requirement_ignored(self):

        service, conn = self.get_service()

        try:

            service.create_staffing_requirement(
                1,
                1,
                1,
                5
            )

            service.create_staffing_requirement(
                1,
                1,
                1,
                5
            )

        finally:

            conn.close()

        self.assertEqual(
            self.read_rows(
                """
                SELECT COUNT(*)
                FROM StaffingRequirements
                """
            ),
            [(1,)]
        )

    def test_update_staffing_requirement_updates_count(self):

        service, conn = self.get_service()

        try:

            service.create_staffing_requirement(
                1,
                1,
                1,
                5
            )

            service.update_staffing_requirement(
                1,
                6
            )

        finally:

            conn.close()

        self.assertEqual(
            self.read_rows(
                """
                SELECT DISTINCT required_count
                FROM StaffingRequirements
                """
            ),
            [(6,)]
        )

    def test_delete_staffing_requirement_removes_rule(self):

        service, conn = self.get_service()

        try:

            service.create_staffing_requirement(
                1,
                1,
                1,
                5
            )

            service.delete_staffing_requirement(
                1
            )

        finally:

            conn.close()

        self.assertEqual(
            self.read_rows(
                """
                SELECT *
                FROM StaffingRequirements
                """
            ),
            []
        )

    # ==================================
    # VALIDATION
    # ==================================

    def test_shift_name_required(self):

        service, conn = self.get_service()

        try:

            with self.assertRaises(
                ValidationError
            ):
                service.availability_service.create_shift(
                    "",
                    "08:00",
                    "16:00"
                )

        finally:

            conn.close()

    def test_required_count_must_be_positive(self):

        service, conn = self.get_service()

        try:

            with self.assertRaises(
                ValidationError
            ):
                service.create_staffing_requirement(
                    1,
                    1,
                    1,
                    0
                )

        finally:

            conn.close()

    def test_create_schedule_persists_record(self):

        service, conn = self.get_service()

        try:

            service.create_schedule("2026-11-09")

        finally:
            conn.close()

        self.assertEqual(
            self.read_rows(
                """
                SELECT week_start
                FROM Schedules
                """
            ),
            [("2026-11-09",)]
        )

    def test_get_week_returns_schedule(self):

        service, conn = self.get_service()

        try:

            service.create_schedule("2026-11-09")

            schedule = service.get_week("2026-11-09")
        
        finally:
            conn.close()

        self.assertIsNotNone(schedule)

        self.assertEqual(schedule.week_start, "2026-11-09")
    
    def test_create_shift_assignment_persists_record(self):
        
        service, conn = self.get_service()

        try:

            schedule = service.create_schedule("2026-11-09")

            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-09",
                8
            )
        
        finally:
            conn.close()

        self.assertEqual(
            self.read_rows(
                """
                SELECT employee_id
                FROM ShiftAssignments
                """
            ),
            [(101,)]
        )

    def test_get_shift_assignments_returns_rows(self):
        
        service, conn = self.get_service()

        try:

            schedule = service.create_schedule("2026-11-09")

            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-09",
                8
            )

            assignments = service.get_shift_assignments(schedule.schedule_id)
        
        finally:
            conn.close()
        
        self.assertEqual(len(assignments), 1)

        self.assertEqual(assignments[0]["employee_id"], 101)

    def test_generate_week_creates_schedule(self):

        service, conn = self.get_service()

        try:

            schedule, _ = service.generate_week("2026-11-09")

        finally:
            conn.close()

        self.assertIsNotNone(schedule)

        self.assertEqual(schedule.week_start, "2026-11-09")

        self.assertEqual(
            self.read_rows(
                """
                SELECT COUNT(*)
                FROM Schedules
                """
            ),
            [(1,)]
        )

    def test_schedule_generation_api_and_workbench_show_selected_week(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                """
                CREATE TABLE Forecasts (
                    forecast_id INTEGER PRIMARY KEY,
                    forecast_date TEXT NOT NULL,
                    projected_sales REAL NOT NULL,
                    projected_sales_low REAL NOT NULL,
                    projected_sales_high REAL NOT NULL,
                    required_labor_hours REAL NOT NULL,
                    labor_budget REAL NOT NULL,
                    labor_percent REAL NOT NULL,
                    uncertainty REAL NOT NULL,
                    status TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                INSERT INTO Forecasts VALUES
                (1, '2026-11-09', 1000, 900, 1100, 20, 180, 18, 1, 'Approved')
                """
            )
            connection.execute(
                "INSERT INTO StaffingRequirements (workday_id, shift_id, role_id, required_count) "
                "VALUES (1, 1, 1, 4)"
            )
            connection.execute(
                "INSERT INTO StaffingRequirements (workday_id, shift_id, role_id, required_count) "
                "VALUES (2, 1, 2, 2)"
            )
            connection.commit()
        finally:
            connection.close()

        with self.client.session_transaction() as session:
            session["_user_id"] = "1"
            session["_fresh"] = True
            session["csrf_token"] = "test-token"
        manager = SimpleNamespace(is_authenticated=True, system_role_id=2, username="manager")
        with patch.object(app.login_manager, "_user_callback", return_value=manager):
            response = self.client.post(
                "/api/schedules/generate",
                json={"week_start": "2026-11-09"},
                headers={"X-CSRF-Token": "test-token"},
            )
            self.assertEqual(response.status_code, 200)
            schedule_id = response.get_json()["schedule_id"]
            self.assertEqual(response.get_json()["summary"]["employees_assigned"], 1)

            page = self.client.get("/schedule?week_start=2026-11-09")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b'value="2026-11-09"', page.data)
            self.assertIn(b'Unfilled Slots', page.data)
            self.assertIn(b'text-warning', page.data)
            self.assertIn(b'5', page.data)
            self.assertIn(
                f"/api/schedules/events?schedule_id={schedule_id}".encode(),
                page.data,
            )
            events = self.client.get(f"/api/schedules/events?schedule_id={schedule_id}")
            self.assertEqual(events.status_code, 200)
            self.assertEqual(len(events.get_json()), 1)

            connection = sqlite3.connect(self.database_path)
            try:
                connection.execute("DELETE FROM StaffingRequirements WHERE workday_id = 2")
                connection.execute("UPDATE StaffingRequirements SET required_count = 1")
                connection.commit()
            finally:
                connection.close()
            page = self.client.get("/schedule?week_start=2026-11-09")
            self.assertIn(b'Unfilled Slots', page.data)
            self.assertIn(b'0', page.data)

    def test_generate_api_reports_missing_forecast_without_creating_schedule(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "CREATE TABLE Forecasts (forecast_date TEXT, status TEXT)"
            )
            connection.commit()
        finally:
            connection.close()
        with self.client.session_transaction() as session:
            session["_user_id"] = "1"
            session["_fresh"] = True
            session["csrf_token"] = "test-token"
        manager = SimpleNamespace(is_authenticated=True, system_role_id=2, username="manager")
        with patch.object(app.login_manager, "_user_callback", return_value=manager):
            response = self.client.post(
                "/api/schedules/generate",
                json={"week_start": "2026-11-09"},
                headers={"X-CSRF-Token": "test-token"},
            )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"]["code"], "FORECAST_MISSING")
        self.assertEqual(self.read_rows("SELECT COUNT(*) FROM Schedules"), [(0,)])

    def test_generate_week_rolls_back_schedule_and_assignments_on_error(self):
        service, conn = self.get_service()
        service.create_staffing_requirement(1, 1, 1, 1)
        original_create = service.scheduling_repository.create_shift_assignment

        def insert_then_fail(*args, **kwargs):
            original_create(*args, **kwargs)
            raise sqlite3.IntegrityError("Simulated database error")

        try:
            with patch.object(
                service.scheduling_repository,
                "create_shift_assignment",
                side_effect=insert_then_fail,
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    service.generate_week("2026-11-09")
        finally:
            conn.close()

        self.assertEqual(self.read_rows("SELECT COUNT(*) FROM Schedules"), [(0,)])
        self.assertEqual(
            self.read_rows("SELECT COUNT(*) FROM ShiftAssignments"),
            [(0,)],
        )

    def test_save_shift_assignments_restores_existing_rows_on_error(self):
        service, conn = self.get_service()
        schedule = service.create_schedule("2026-11-09")
        service.create_shift_assignment(
            schedule.schedule_id,
            101,
            1,
            1,
            "2026-11-09",
            8,
        )
        original_rows = conn.execute(
            "SELECT schedule_id, employee_id, role_id, shift_id, schedule_date, hours "
            "FROM ShiftAssignments ORDER BY assignment_id"
        ).fetchall()
        original_create = service.scheduling_repository.create_shift_assignment

        def insert_then_fail(*args, **kwargs):
            original_create(*args, **kwargs)
            raise sqlite3.IntegrityError("Simulated database error")

        try:
            with patch.object(
                service.scheduling_repository,
                "create_shift_assignment",
                side_effect=insert_then_fail,
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    service.save_shift_assignments(
                        1,
                        {
                            "schedule_id": schedule.schedule_id,
                            "schedule_date": "2026-11-09",
                            "assignments": [{"employee_id": 101, "role_id": 1}],
                        },
                    )

            remaining_rows = conn.execute(
                "SELECT schedule_id, employee_id, role_id, shift_id, schedule_date, hours "
                "FROM ShiftAssignments ORDER BY assignment_id"
            ).fetchall()
        finally:
            conn.close()
        self.assertEqual(
            [tuple(row) for row in remaining_rows],
            [tuple(row) for row in original_rows],
        )

    def test_save_shift_assignments_records_actual_shift_duration(self):
        service, conn = self.get_service()
        try:
            conn.execute("UPDATE Shifts SET end_time = '11:15' WHERE shift_id = 1")
            conn.commit()
            schedule = service.create_schedule("2026-11-09")
            service.save_shift_assignments(
                1,
                {
                    "schedule_id": schedule.schedule_id,
                    "schedule_date": "2026-11-09",
                    "assignments": [{"employee_id": 101, "role_id": 1}],
                },
            )
            assignments = service.get_shift_assignments(schedule.schedule_id)
        finally:
            conn.close()
        self.assertEqual([assignment.hours for assignment in assignments], [3.25])

    def test_save_shift_assignments_rejects_weekly_hours_limit(self):
        service, conn = self.get_service()
        try:
            conn.execute(
                "UPDATE Employees SET max_hours_per_week = 9 WHERE employee_id = 101"
            )
            conn.commit()
            schedule = service.create_schedule("2026-11-09")
            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-10",
                8,
            )

            with self.assertRaises(RuleViolationError) as error:
                service.save_shift_assignments(
                    1,
                    {
                        "schedule_id": schedule.schedule_id,
                        "schedule_date": "2026-11-09",
                        "assignments": [{"employee_id": 101, "role_id": 1}],
                    },
                )

            assignments = service.get_shift_assignments(schedule.schedule_id)
        finally:
            conn.close()

        self.assertEqual(error.exception.details[0]["rule"], "WEEKLY_HOUR_LIMIT")
        self.assertEqual(error.exception.details[0]["employee_name"], "April Example")
        self.assertEqual(
            [(assignment.schedule_date, assignment.hours) for assignment in assignments],
            [("2026-11-10", 8)],
        )

    def test_create_shift_assignment_rejects_weekly_hours_limit(self):
        service, conn = self.get_service()
        try:
            conn.execute(
                "UPDATE Employees SET max_hours_per_week = 9 WHERE employee_id = 101"
            )
            conn.commit()
            schedule = service.create_schedule("2026-11-09")
            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-10",
                8,
            )

            with self.assertRaises(RuleViolationError) as error:
                service.create_shift_assignment(
                    schedule.schedule_id,
                    101,
                    1,
                    1,
                    "2026-11-11",
                    2,
                )
        finally:
            conn.close()

        self.assertEqual(error.exception.details[0]["rule"], "WEEKLY_HOUR_LIMIT")
        self.assertEqual(error.exception.details[0]["employee_name"], "April Example")

    def test_generate_week_uses_shift_duration_for_hours_limits_and_cost(self):
        service, conn = self.get_service()
        try:
            conn.execute("UPDATE Shifts SET end_time = '12:30' WHERE shift_id = 1")
            conn.execute("UPDATE Employees SET max_hours_per_week = 9 WHERE employee_id = 101")
            conn.commit()
            service.create_staffing_requirement(1, 1, 1, 1)
            service.create_staffing_requirement(2, 1, 1, 1)

            schedule, summary = service.generate_week("2026-11-09")
            assignments = service.get_shift_assignments(schedule.schedule_id)
        finally:
            conn.close()

        self.assertEqual([assignment.hours for assignment in assignments], [4.5, 4.5])
        self.assertEqual(summary["daily_labor_cost"], {
            "2026-11-09": 90.0,
            "2026-11-10": 90.0,
        })

    def test_invalid_shift_duration_does_not_replace_assignments(self):
        service, conn = self.get_service()
        try:
            schedule = service.create_schedule("2026-11-09")
            service.create_shift_assignment(
                schedule.schedule_id, 101, 1, 1, "2026-11-09", 8,
            )
            conn.execute("UPDATE Shifts SET end_time = '08:00' WHERE shift_id = 1")
            conn.commit()
            with self.assertRaises(ValidationError):
                service.save_shift_assignments(
                    1,
                    {
                        "schedule_id": schedule.schedule_id,
                        "schedule_date": "2026-11-09",
                        "assignments": [{"employee_id": 101, "role_id": 1}],
                    },
                )
            assignments = service.get_shift_assignments(schedule.schedule_id)
        finally:
            conn.close()
        self.assertEqual([assignment.hours for assignment in assignments], [8])

    def test_generate_week_creates_shift_assignments(self):

        service, conn = self.get_service()

        try:

            service.create_staffing_requirement(
                1,
                1,
                1,
                2
            )

            schedule, _ = service.generate_week(
                "2026-11-09"
            )

            assignments = service.get_shift_assignments(
                schedule.schedule_id
            )

        finally:

            conn.close()

        self.assertEqual(
            len(assignments),
            1
        )

    def test_generate_week_assigns_employee_by_role(self):

        service, conn = self.get_service()

        try:

            # Associate staffing requirement
            service.create_staffing_requirement(
                1,  # Monday
                1,  # Morning Shift
                1,  # Associate Role
                1
            )

            schedule, _ = service.generate_week(
                "2026-11-09"
            )

            assignments = service.get_shift_assignments(
                schedule.schedule_id
            )

        finally:

            conn.close()

        self.assertEqual(
            len(assignments),
            1
        )

        # Verify assigned employee is the Associate
        self.assertEqual(
            assignments[0]["employee_id"],
            101
        )

        self.assertEqual(
            assignments[0]["role_id"],
            1
        )

    def test_generate_week_skips_role_with_no_matching_employee(self):

        service, conn = self.get_service()

        try:

            # Manager role requirement
            service.create_staffing_requirement(
                1,  # Monday
                1,  # Morning Shift
                2,  # Manager Role
                1
            )

            # Remove all employees assigned to Manager role
            conn.execute("""
                DELETE FROM Employees
                WHERE role_id = 2
            """)
            conn.commit()

            schedule, _ = service.generate_week(
                "2026-11-09"
            )

            assignments = service.get_shift_assignments(
                schedule.schedule_id
            )

        finally:

            conn.close()

        self.assertEqual(
            len(assignments),
            0
        )

    def test_generate_week_skips_unavailable_employee(self):

        service, conn = self.get_service()

        try:
            conn.execute(
                "UPDATE EmployeeAvailability SET availability = 0 "
                "WHERE employee_id = 101 AND shift_id = 1 AND workday_id = 1"
            )
            conn.commit()

            service.create_staffing_requirement(
                1,  # Monday
                1,  # Morning Shift
                1,  # Associate
                1
            )

            schedule, _ = service.generate_week(
                "2026-11-09"
            )

            assignments = service.get_shift_assignments(
                schedule.schedule_id
            )

        finally:

            conn.close()

        self.assertEqual(
            len(assignments),
            0
        )

    def test_generate_week_assigns_employee_without_matching_availability(self):
        service, conn = self.get_service()
        try:
            conn.execute("DELETE FROM EmployeeAvailability WHERE workday_id = 1")
            conn.commit()
            service.create_staffing_requirement(1, 1, 1, 1)

            schedule, _ = service.generate_week("2026-11-09")
            assignments = service.get_shift_assignments(schedule.schedule_id)
        finally:
            conn.close()

        self.assertEqual(len(assignments), 1)
        self.assertEqual(assignments[0].employee_id, 101)

    def test_generate_week_skips_employee_with_time_off_and_no_availability_row(self):
        service, conn = self.get_service()
        try:
            conn.execute("DELETE FROM EmployeeAvailability WHERE workday_id = 1")
            conn.execute(
                "INSERT INTO TimeOffRequests(employee_id, start_date, end_date, status) "
                "VALUES (101, '2026-11-09', '2026-11-09', 'Approved')"
            )
            conn.commit()
            service.create_staffing_requirement(1, 1, 1, 1)

            schedule, _ = service.generate_week("2026-11-09")
            assignments = service.get_shift_assignments(schedule.schedule_id)
        finally:
            conn.close()

        self.assertEqual(assignments, [])
    
    def test_generate_week_skips_employee_exceeding_weekly_hour_limit(self):

        service, conn = self.get_service()

        try:

            schedule = service.create_schedule(
                "2026-11-09"
            )

            # Employee already at max weekly hours
            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-09",
                40
            )

            service.create_staffing_requirement(
                1,  # Monday
                1,  # Morning Shift
                1,  # Associate
                1
            )

            generated_schedule, _ = service.generate_week(
                "2026-11-09"
            )

            assignments = service.get_shift_assignments(
                generated_schedule.schedule_id
            )

        finally:

            conn.close()

        self.assertEqual(
            len(assignments),
            1
        )

    def test_get_employee_hours_for_week(self):

        service, conn = self.get_service()

        try:

            schedule = service.create_schedule("2026-11-09")

            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-09",
                8
            )

            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-10",
                8
            )

            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-15",
                4,
            )
            conn.execute(
                """
                INSERT INTO ShiftAssignments(
                    schedule_id, employee_id, employee_name, role_id,
                    role_name, shift_id, schedule_date, hours
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    schedule.schedule_id,
                    101,
                    "April Example",
                    1,
                    "Associate",
                    1,
                    "2026-11-16",
                    40,
                ),
            )

            hours = service.scheduling_repository.get_employee_hours_for_week(101, "2026-11-09")
        
        finally:
            conn.close()

        self.assertEqual(hours, 20)

    def test_generate_week_prevents_overlapping_assignments(self):

        service, conn = self.get_service()

        try:

            # Existing shift
            service.create_staffing_requirement(
                1,  # Monday
                1,  # Morning Shift
                1,  # Associate
                1
            )

            schedule = service.create_schedule(
                "2026-11-09"
            )

            service.create_shift_assignment(
                schedule.schedule_id,
                101,
                1,
                1,
                "2026-11-09",
                8
            )

            # Add a second overlapping shift
            conn.execute(
                """
                INSERT INTO Shifts(
                    shift_id,
                    shift_name,
                    start_time,
                    end_time
                )
                VALUES(
                    2,
                    'Overlapping Shift',
                    '12:00',
                    '20:00'
                )
                """
            )

            conn.execute(
                """
                INSERT INTO EmployeeAvailability(employee_id, shift_id, workday_id, availability)
                VALUES (101, 2, 1, 1)
                """
            )
            conn.commit()

            service.create_staffing_requirement(
                1,  # Monday
                2,  # Overlapping Shift
                1,  # Associate
                1
            )

            generated_schedule, _ = service.generate_week(
                "2026-11-09"
            )

            assignments = service.get_shift_assignments(
                generated_schedule.schedule_id
            )

        finally:

            conn.close()

        self.assertFalse(
            any(
                assignment["shift_id"] == 2
                for assignment in assignments
            )
        )
        
    def test_time_off_prevents_scheduling_on_approved_dates(self):

        service, conn = self.get_service()

        try:
            conn.execute("""
                INSERT INTO TimeOffRequests(employee_id, start_date, end_date, status)
                VALUES (?, ?, ?, ?)
            """, (101, "2026-11-09", "2026-11-13", "Approved"))
            conn.commit()

            service.create_staffing_requirement(
                1,
                1,
                1,
                1
            )

            schedule, _ = service.generate_week(
                "2026-11-09"
            )

            assignments = service.get_shift_assignments(
                schedule["schedule_id"]
            )

        finally:
            conn.close()

        self.assertEqual(
            len(assignments),
            0
        )
    
    

if __name__ == "__main__":
    unittest.main()