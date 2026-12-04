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

from app import app
from availability.AvailabilityRoutes import DEFAULT_PAGE_SIZE


ROOT = Path(__file__).resolve().parent.parent
START_DATE = date(2020, 1, 1)
TOKEN = "benchmark-csrf-token"
MODULES = (
    "authentication", "employee_management", "availability",
    "forecasting", "scheduling", "user_management", "assistant",
)
DEFAULT_SIZES = [500, 1000, 10000]
FIELDS = ("database_size", "operation", "iteration", "elapsed_ms", "http_status",
          "result", "details", "assistant_status", "assistant_query_type",
          "assistant_degraded")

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
            "VALUES (?, 1, 1, 1)",
            ((i,) for i in islice((i for i in range(1, size + 1) if i != 9), size - 21)),
        )
        connection.executemany(
            "INSERT INTO Forecasts (forecast_date, projected_sales, projected_sales_low, "
            "projected_sales_high, required_labor_hours, labor_budget) VALUES (?, 1000, 900, 1100, 10, 180)",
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
            ((i + 1, i + 1, (START_DATE + timedelta(days=i)).isoformat())
             for i in range(size)),
        )
    return database


def check_response(response, status, description):
    if response.status_code != status:
        raise RuntimeError(
            f"{description}: expected HTTP {status}, got {response.status_code}: "
            f"{response.get_data(as_text=True)[:500]}"
        )


def operations(client, manager_client, database, size):
    """Describe requests and checks; all validation and cleanup is outside timing."""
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
        return app.test_client().post(
            "/login", data={"username": "admin", "password": "password"})

    def check_login(response):
        if not response.location or not response.location.endswith("/dashboard"):
            raise RuntimeError("login did not reach the dashboard")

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

    def check_assistant(response, query_type):
        body = response.get_json()
        if (body.get("status") != "answered" or body.get("query_type") != query_type
                or not isinstance(body.get("degraded"), bool)):
            raise RuntimeError(f"unexpected assistant response: {body}")

    return [
        ("authentication", "login_page", lambda: app.test_client().get("/login"), 200, None),
        ("authentication", "login", login, 302, check_login),
        ("employee_management", "employee_page", lambda: client.get("/employees"), 200, None),
        ("employee_management", "list_employees", lambda: client.get("/api/employees"), 200,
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
        ("scheduling", "schedule_page", lambda: client.get("/schedule?week_start=2020-01-01"),
         200, None),
        ("scheduling", "schedule_events", lambda: client.get("/api/schedules/events?schedule_id=1"),
         200, lambda r: check_length(r, 1)),
        ("user_management", "users_page", lambda: client.get("/users"), 200, None),
        ("user_management", "list_users", lambda: client.get("/api/users"), 200,
         lambda r: check_length(r, size)),
        ("assistant", "assistant_page", lambda: client.get("/ai"), 200, None),
        ("assistant", "query_available", lambda: client.post(
            "/api/assistant/query", json={"question": "Who is available for morning shift on 2020-01-01?"}),
         200, lambda r: check_assistant(r, "AVAILABLE_FOR_SHIFT")),
        ("assistant", "query_qualified", lambda: client.post(
            "/api/assistant/query", json={"question": "Who is qualified as Example Associate?"}),
         200, lambda r: check_assistant(r, "QUALIFIED_FOR_SHIFT")),
        ("assistant", "query_food_handler", lambda: client.post(
            "/api/assistant/query", json={"question": "Who is qualified as Food Handler Certified?"}),
         200, lambda r: check_assistant(r, "QUALIFIED_FOR_SHIFT")),
    ]


def run_benchmarks(sizes, repeats, output_directory):
    if not sizes or any(not 21 <= size <= 1_000_000 for size in sizes):
        raise ValueError("sizes must contain integers between 21 and 1000000")
    if repeats < 1:
        raise ValueError("repeats must be positive")
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    failed = False
    old_database, old_testing = app.config["DATABASE"], app.config["TESTING"]
    with ExitStack() as stack:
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
                        response = client.post("/login", data={"username": "admin", "password": "password"})
                        check_response(response, 302, "benchmark login")
                        if not response.location or not response.location.endswith("/dashboard"):
                            raise RuntimeError("benchmark login did not reach the dashboard")
                        with client.session_transaction() as session:
                            session["csrf_token"] = TOKEN
                        manager_client = app.test_client()
                        response = manager_client.post(
                            "/login", data={"username": "bob", "password": "password"})
                        check_response(response, 302, "manager login")
                        if not response.location or not response.location.endswith("/dashboard"):
                            raise RuntimeError("manager login did not reach the dashboard")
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
                                    if validate:
                                        validate(response)
                                    if name.startswith("query_"):
                                        assistant = response.get_json()
                                        row.update(assistant_status=assistant["status"],
                                                   assistant_query_type=assistant["query_type"],
                                                   assistant_degraded=assistant["degraded"])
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
    args = parser.parse_args()
    return 0 if run_benchmarks(args.sizes, args.repeats, args.output_dir) else 1


if __name__ == "__main__":
    sys.exit(main())
