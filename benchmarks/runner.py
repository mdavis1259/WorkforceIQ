"""Run opt-in, isolated Flask benchmarks and write one CSV per module."""

import argparse
from contextlib import ExitStack, closing
import csv
from datetime import date, timedelta
from itertools import islice
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from unittest.mock import patch

from app import app
from assistant.OllamaClient import OllamaError
from availability.AvailabilityRoutes import DEFAULT_PAGE_SIZE


ROOT = Path(__file__).resolve().parent.parent
START_DATE = date(2020, 1, 1)
BUDGET_WEEK = date(2020, 1, 6)
BUDGET_SCHEDULE_ID = (BUDGET_WEEK - START_DATE).days + 1
TOKEN = "benchmark-csrf-token"
MODULES = (
    "authentication", "employee_management", "availability",
    "forecasting", "scheduling", "user_management", "assistant",
)
DEFAULT_SIZES = [50, 150, 500, 1000, 5000, 10000]
FIELDS = ("database_size", "operation", "iteration", "elapsed_ms", "http_status",
          "result", "details", "assistant_status", "assistant_query_type",
          "assistant_degraded")
SCALED_TABLES = (
    "SystemRoles", "Roles", "Employees", "Qualifications", "EmployeeQualifications",
    "Users", "Workdays", "Shifts", "DemandHistory", "Forecasts",
    "StaffingRequirements", "Schedules", "ShiftAssignments", "EmployeeAvailability",
    "TimeOffRequests",
)

def time_off_page_error(body, size):
    expected_total = size - 2
    expected_rows = min(DEFAULT_PAGE_SIZE, expected_total)
    actual_rows = body.count('<tr class="time-off-row"')
    if actual_rows != expected_rows:
        return f"expected {expected_rows} time-off rows, got {actual_rows}"
    match = re.search(r'Page 1 of (\d+) \((\d+) requests\)', body)
    expected_pages = max(1, (expected_total + DEFAULT_PAGE_SIZE - 1) // DEFAULT_PAGE_SIZE)
    if not match or (int(match.group(1)), int(match.group(2))) != (expected_pages, expected_total):
        return f"expected {expected_total} total requests across {expected_pages} pages"
    return ""


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def database_size(value):
    number = positive_int(value)
    # 21 availability records are needed for the administrator's full grid.
    if not 21 <= number <= 1_000_000:
        raise argparse.ArgumentTypeError("size must be between 21 and 1000000")
    return number


def create_database(directory, size):
    """Run the actual database initializer in a temporary directory, then scale it."""
    initializer = directory / "init_db.py"
    shutil.copyfile(ROOT / "database" / "init_db.py", initializer)
    subprocess.run([sys.executable, str(initializer)], check=True,
                   stdout=subprocess.DEVNULL)
    database = directory / "workforce.db"
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executemany(
            "INSERT INTO SystemRoles (role_name, description) VALUES (?, 'Benchmark only')",
            ((f"Synthetic system role {i:07d}",) for i in range(4, size)),
        )
        connection.executemany(
            "INSERT INTO Roles (role_name, system_role_id) VALUES (?, 1)",
            ((f"Synthetic role {i:07d}",) for i in range(3, size)),
        )
        connection.executemany(
            "INSERT INTO Qualifications (qualification_name) VALUES (?)",
            ((f"Synthetic qualification {i:07d}",) for i in range(5, size)),
        )
        connection.executemany(
            "INSERT INTO Workdays (workday_id, day_name, active) VALUES (?, ?, 0)",
            ((i, f"Synthetic day {i:07d}") for i in range(8, size + 1)),
        )
        connection.executemany(
            "INSERT INTO Shifts (shift_name, start_time, end_time, active) "
            "VALUES (?, '08:00', '12:00', 0)",
            ((f"Synthetic shift {i:07d}",) for i in range(3, size)),
        )
        connection.executemany(
            "INSERT INTO Employees (role_id, first_name, last_name, hourly_rate) "
            "VALUES (1, ?, ?, 15)",
            (("Employee", f"Synthetic{i:07d}") for i in range(10, size + 1)),
        )
        connection.executemany(
            "INSERT INTO Users (username, password, system_role_id, employee_id, "
            "force_password_reset) VALUES (?, ?, 1, ?, 0)",
            ((f"synthetic{i}", "not-a-login", i) for i in range(10, size + 1)),
        )
        connection.execute("DELETE FROM EmployeeQualifications")
        connection.executemany(
            "INSERT INTO EmployeeQualifications (employee_id, qualification_id) VALUES (?, 1)",
            ((i,) for i in range(1, size + 1)),
        )
        connection.execute("DELETE FROM DemandHistory")
        connection.executemany(
            "INSERT INTO DemandHistory (demand_date, sales_amount) VALUES (?, 1000)",
            (((START_DATE + timedelta(days=i)).isoformat(),) for i in range(size)),
        )
        connection.execute("DELETE FROM StaffingRequirements")
        connection.executemany(
            "INSERT INTO StaffingRequirements (workday_id, shift_id, role_id, required_count) "
            "VALUES (1, 1, ?, 1)",
            ((i,) for i in range(1, size + 1)),
        )
        connection.execute("DELETE FROM TimeOffRequests")
        connection.executemany(
            "INSERT INTO TimeOffRequests (employee_id, start_date, end_date, status) "
            "VALUES (?, '2026-01-01', '2026-01-01', 'Pending')",
            ((i,) for i in range(1, size + 1)),
        )
        connection.executemany(
            "INSERT INTO EmployeeAvailability (employee_id, shift_id, workday_id, availability) "
            "VALUES (?, ?, ?, 1)",
            ((9, shift, day) for shift in range(1, 4) for day in range(1, 8)),
        )
        connection.executemany(
            "INSERT INTO EmployeeAvailability (employee_id, shift_id, workday_id, availability) "
            "VALUES (?, 1, 3, 1)",
            ((i,) for i in islice((i for i in range(1, size + 1) if i != 9), size - 21)),
        )
        connection.executemany(
            "INSERT INTO Forecasts (forecast_date, projected_sales, projected_sales_low, "
            "projected_sales_high, required_labor_hours, labor_budget, status) "
            "VALUES (?, 1000, 900, 1100, 10, 180, 'Approved')",
            (((START_DATE + timedelta(days=i)).isoformat(),) for i in range(size)),
        )
        connection.executemany(
            "INSERT INTO Schedules (week_start, status) VALUES (?, 'Draft')",
            (((START_DATE + timedelta(days=i)).isoformat(),) for i in range(size)),
        )
        connection.executemany(
            "INSERT INTO ShiftAssignments (schedule_id, employee_id, employee_name, "
            "role_id, role_name, shift_id, schedule_date, hours) "
            "VALUES (?, ?, 'Synthetic Employee', 1, 'Example Associate', 1, ?, 4)",
            ((BUDGET_SCHEDULE_ID, i + 1, BUDGET_WEEK.isoformat())
             for i in range(size)),
        )
        for table in SCALED_TABLES:
            count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            if count != size:
                raise RuntimeError(f"{table}: expected {size} records, got {count}")
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"benchmark database has foreign key violations: {violations[:5]}")
    return database


def check_response(response, status, description):
    if response.status_code != status:
        raise RuntimeError(
            f"{description}: expected HTTP {status}, got {response.status_code}: "
            f"{response.get_data(as_text=True)[:500]}"
        )


def set_csrf_token(client):
    with client.session_transaction() as session:
        session["csrf_token"] = TOKEN


def sign_in(client, username):
    set_csrf_token(client)
    response = client.post(
        "/login", data={"username": username, "password": "password", "csrf_token": TOKEN})
    check_response(response, 302, f"{username} login")
    if not response.location or not response.location.endswith("/dashboard"):
        raise RuntimeError(f"{username} login did not reach the dashboard")
    set_csrf_token(client)


def operations(client, manager_client, database, size):
    """Describe requests and checks; all validation and cleanup is outside timing."""
    login_client = app.test_client()
    set_csrf_token(login_client)
    with closing(sqlite3.connect(database)) as connection:
        expected_cost = connection.execute(
            "SELECT SUM(hourly_rate * 4) FROM Employees"
        ).fetchone()[0]
    payload = {"first_name": "Benchmark", "last_name": "Employee", "role_id": 1,
               "hourly_rate": 18.5, "max_hours_per_week": 40,
               "preferred_hours_per_week": 32}

    def create():
        return client.post("/api/employees", json=payload,
                           headers={"X-CSRF-Token": TOKEN})

    def cleanup_employee(response):
        employee_id = response.get_json()["employee_id"]
        with closing(sqlite3.connect(database)) as connection, connection:
            deleted = connection.execute(
                "DELETE FROM Employees WHERE employee_id = ?", (employee_id,)
            ).rowcount
            if deleted != 1:
                raise RuntimeError("created employee was not found during cleanup")

    def login():
        return login_client.post(
            "/login", data={"username": "admin", "password": "password", "csrf_token": TOKEN})

    def check_login(response):
        if not response.location or not response.location.endswith("/dashboard"):
            raise RuntimeError("login did not reach the dashboard")
        with login_client.session_transaction() as session:
            session.clear()
            session["csrf_token"] = TOKEN

    def check_total(response, key, expected):
        actual = response.get_json()[key]
        if actual != expected:
            raise RuntimeError(f"expected {key}={expected}, got {actual}")

    def check_length(response, expected):
        actual = len(response.get_json())
        if actual != expected:
            raise RuntimeError(f"expected {expected} records, got {actual}")

    def check_time_off_page(response):
        error = time_off_page_error(response.get_data(as_text=True), size)
        if error:
            raise RuntimeError(error)

    def check_schedule_events(response):
        events = response.get_json()
        if len(events) != 1 or events[0]["title"] != f"Morning Shift: ({size})":
            raise RuntimeError(f"expected one event containing {size} assignments")

    def check_shift_management(response):
        body = response.get_data(as_text=True)
        for label, actual, expected in (
            ("active shifts", body.count('id="edit-shift-'), 3),
            ("requirements", body.count('id="edit-requirement-'), size),
            ("workday inputs", body.count('name="workday_ids"'), size * 2),
        ):
            if actual != expected:
                raise RuntimeError(f"expected {expected} {label}, got {actual}")
        if f"Synthetic role {size - 1:07d}" not in body:
            raise RuntimeError("expected synthetic role missing from shift management")

    def check_assistant(response, query_type, expected):
        body = response.get_json()
        if (body.get("status") != "answered" or body.get("query_type") != query_type
                or not isinstance(body.get("degraded"), bool)
                or len(body.get("employees", [])) != expected):
            raise RuntimeError(
                f"unexpected assistant response: status={body.get('status')}, "
                f"query_type={body.get('query_type')}, "
                f"employees={len(body.get('employees', []))}, expected={expected}")

    def check_budget(response):
        check_assistant(response, "SCHEDULE_WITHIN_BUDGET", 0)
        budget = response.get_json().get("budget", {})
        expected_budget = 7 * 180
        if (budget.get("week_start") != BUDGET_WEEK.isoformat()
                or budget.get("projected_labor_cost") != expected_cost
                or budget.get("labor_budget") != expected_budget
                or budget.get("within_budget") != (expected_cost <= expected_budget)
                or len(budget.get("days", [])) != 7):
            raise RuntimeError(f"unexpected budget response: {budget}")

    return [
        ("authentication", "login_page", lambda: app.test_client().get("/login"), 200, None),
        ("authentication", "login", login, 302, check_login),
        ("employee_management", "employee_page", lambda: client.get("/employees"), 200, None),
        ("employee_management", "list_employees", lambda: client.get("/api/employees"), 200,
         lambda r: check_total(r, "total", size)),
        ("employee_management", "search_qualification",
         lambda: client.get("/api/employees?search=Food+Handler+Certified"), 200,
         lambda r: check_total(r, "total", size)),
        ("employee_management", "add_employee", create, 201, cleanup_employee),
        ("availability", "availability_selector", lambda: client.get("/availability"), 200, None),
        ("availability", "availability_page", lambda: client.get("/availability/9"), 200, None),
        ("availability", "manager_time_off_all", lambda: manager_client.get("/time-off-all"),
         200, check_time_off_page),
        ("forecasting", "forecast_page", lambda: client.get("/forecast?week_start=2020-01-01"),
         200, None),
        ("forecasting", "forecast_range",
         lambda: client.get("/api/forecasts?from=2020-01-01&to=2020-01-14"), 200,
         lambda r: check_length(r, 14)),
        ("forecasting", "forecast_all",
         lambda: client.get(f"/api/forecasts?from={START_DATE}&to={START_DATE + timedelta(days=size - 1)}"),
         200, lambda r: check_length(r, size)),
        ("scheduling", "schedule_page", lambda: client.get(f"/schedule?week_start={BUDGET_WEEK}"),
         200, None),
        ("scheduling", "schedule_events",
         lambda: client.get(f"/api/schedules/events?schedule_id={BUDGET_SCHEDULE_ID}"),
         200, check_schedule_events),
        ("scheduling", "shift_management", lambda: manager_client.get("/shift_management"),
         200, check_shift_management),
        ("user_management", "users_page", lambda: client.get("/users"), 200, None),
        ("user_management", "list_users", lambda: client.get("/api/users"), 200,
         lambda r: check_length(r, size)),
        ("assistant", "assistant_page", lambda: client.get("/ai"), 200, None),
        ("assistant", "query_available", lambda: client.post(
            "/api/assistant/query", json={"question": "Who is available for morning shift on 2020-01-01?"}),
         200, lambda r: check_assistant(r, "AVAILABLE_FOR_SHIFT", size)),
        ("assistant", "query_qualified", lambda: client.post(
            "/api/assistant/query", json={"question": "Who is qualified as Example Associate?"}),
         200, lambda r: check_assistant(r, "QUALIFIED_FOR_SHIFT", size - 3)),
        ("assistant", "query_food_handler", lambda: client.post(
            "/api/assistant/query", json={"question": "Who is qualified as Food Handler Certified?"}),
         200, lambda r: check_assistant(r, "QUALIFIED_FOR_SHIFT", size)),
        ("assistant", "query_budget", lambda: client.post(
            "/api/assistant/query", json={"question": f"Is the schedule for {BUDGET_WEEK} within budget?"}),
         200, check_budget),
    ]


def run_benchmarks(sizes, repeats, output_directory, assistant_mode="fallback"):
    if not sizes or any(not 21 <= size <= 1_000_000 for size in sizes):
        raise ValueError("sizes must contain integers between 21 and 1000000")
    if repeats < 1:
        raise ValueError("repeats must be positive")
    if assistant_mode not in ("fallback", "live"):
        raise ValueError("assistant_mode must be fallback or live")
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    failed = False
    old_database, old_testing = app.config["DATABASE"], app.config["TESTING"]
    with ExitStack() as stack:
        if assistant_mode == "fallback":
            stack.enter_context(patch(
                "assistant.OllamaClient.OllamaClient.generate_json",
                side_effect=OllamaError("benchmark fallback mode")))
        files = {module: stack.enter_context((output_directory / f"{module}.csv").open(
            "w", newline="", encoding="utf-8")) for module in (*MODULES, "errors")}
        writers = {module: csv.DictWriter(file, fieldnames=FIELDS)
                   for module, file in files.items()}
        for writer in writers.values():
            writer.writeheader()
        try:
            app.config["TESTING"] = True
            for size in sizes:
                print(f"Benchmarking {size:,} records per scaled table...", flush=True)
                try:
                    with tempfile.TemporaryDirectory(prefix="workforceiq-benchmark-") as temp:
                        database = create_database(Path(temp), size)
                        app.config["DATABASE"] = str(database)
                        client = app.test_client()
                        sign_in(client, "admin")
                        manager_client = app.test_client()
                        sign_in(manager_client, "bob")
                        for module, name, request, status, validate in operations(
                                client, manager_client, database, size):
                            print(f"  {module}/{name}", flush=True)
                            for iteration in range(repeats + 1):
                                row = {"database_size": size, "operation": name,
                                       "iteration": iteration, "result": "ok"}
                                start = perf_counter_ns()
                                try:
                                    response = request()
                                    row["elapsed_ms"] = f"{(perf_counter_ns() - start) / 1_000_000:.6f}"
                                    row["http_status"] = response.status_code
                                    check_response(response, status, f"{module}/{name}")
                                    if name.startswith("query_"):
                                        assistant = response.get_json()
                                        row.update(assistant_status=assistant["status"],
                                                   assistant_query_type=assistant["query_type"],
                                                   assistant_degraded=assistant["degraded"])
                                        if assistant_mode == "live" and assistant["degraded"]:
                                            raise RuntimeError("live assistant fell back to keyword parsing")
                                    if validate:
                                        validate(response)
                                except Exception as error:
                                    row["result"] = "error"
                                    row["details"] = f"{type(error).__name__}: {error}"
                                    if "elapsed_ms" not in row:
                                        row["elapsed_ms"] = f"{(perf_counter_ns() - start) / 1_000_000:.6f}"
                                    failed = True
                                    print(f"    FAILED iteration {iteration}: {row['details']}", flush=True)
                                if iteration or row["result"] == "error":
                                    writers[module].writerow(row)
                                    files[module].flush()
                except Exception as error:
                    failed = True
                    details = f"{type(error).__name__}: {error}"
                    print(f"  SETUP FAILED: {details}", flush=True)
                    writers["errors"].writerow({"database_size": size, "operation": "setup",
                                                "result": "error", "details": details})
                    files["errors"].flush()
        finally:
            app.config["DATABASE"], app.config["TESTING"] = old_database, old_testing
    print(f"Wrote results to {output_directory}")
    return not failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=database_size, nargs="+", default=DEFAULT_SIZES)
    parser.add_argument("--repeats", type=positive_int, default=3)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "benchmarks" / "results")
    parser.add_argument("--assistant-mode", choices=("fallback", "live"), default="fallback")
    args = parser.parse_args()
    return 0 if run_benchmarks(args.sizes, args.repeats, args.output_dir, args.assistant_mode) else 1


if __name__ == "__main__":
    sys.exit(main())
