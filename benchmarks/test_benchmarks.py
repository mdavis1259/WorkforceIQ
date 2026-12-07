import csv
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from app import app
from assistant.OllamaClient import OllamaError
from benchmarks.runner import (
    BUDGET_SCHEDULE_ID, BUDGET_WEEK, DEFAULT_SIZES, MODULES, SCALED_TABLES,
    create_database, run_benchmarks, time_off_page_error,
)


class BenchmarkTests(unittest.TestCase):
    def test_time_off_page_check_rejects_wrong_total(self):
        body = '<tr class="time-off-row"' * 25 + "Page 1 of 2 (27 requests)"
        self.assertEqual(time_off_page_error(body, 29), "")
        self.assertIn("total", time_off_page_error(body, 30))

    def test_seeded_tables_have_requested_sizes(self):
        with tempfile.TemporaryDirectory() as temp:
            database = create_database(Path(temp), 30)
            with closing(sqlite3.connect(database)) as connection:
                tables = {row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%'"
                )}
                self.assertEqual(tables, set(SCALED_TABLES))
                for table in SCALED_TABLES:
                    with self.subTest(table=table):
                        count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                        self.assertEqual(count, 30)
                self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM ShiftAssignments "
                    "WHERE schedule_id = ? AND schedule_date = ?",
                    (BUDGET_SCHEDULE_ID, BUDGET_WEEK.isoformat())
                ).fetchone()[0], 30)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM Forecasts WHERE forecast_date BETWEEN ? AND ? "
                    "AND status = 'Approved'",
                    (BUDGET_WEEK.isoformat(), "2020-01-12")
                ).fetchone()[0], 7)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM EmployeeQualifications WHERE qualification_id = 1"
                ).fetchone()[0], 30)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM Workdays WHERE active = 1"
                ).fetchone()[0], 7)
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM Shifts WHERE active = 1"
                ).fetchone()[0], 3)

    def test_default_sizes(self):
        self.assertEqual(DEFAULT_SIZES, [50, 150, 500, 1000, 5000, 10000])

    def test_runs_all_modules_and_writes_separate_csvs(self):
        previous_config = app.config["DATABASE"], app.config["TESTING"]
        with tempfile.TemporaryDirectory() as temp:
            with patch("assistant.OllamaClient.OllamaClient.generate_json",
                       side_effect=OllamaError("model unavailable")):
                self.assertTrue(run_benchmarks([21, 25], 2, temp))
            for module in MODULES:
                with self.subTest(module=module):
                    with (Path(temp) / f"{module}.csv").open(newline="", encoding="utf-8") as file:
                        rows = list(csv.DictReader(file))
                    self.assertTrue(rows)
                    self.assertEqual({int(row["database_size"]) for row in rows}, {21, 25})
                    if module == "availability":
                        self.assertIn("manager_time_off_all", {row["operation"] for row in rows})
                    if module == "forecasting":
                        self.assertIn("forecast_all", {row["operation"] for row in rows})
                    if module == "employee_management":
                        self.assertIn("search_qualification", {row["operation"] for row in rows})
                    if module == "scheduling":
                        self.assertIn("shift_management", {row["operation"] for row in rows})
                    if module == "assistant":
                        self.assertTrue({"query_available", "query_qualified", "query_food_handler",
                                         "query_budget"}
                                        <= {row["operation"] for row in rows})
                        for row in rows:
                            self.assertEqual(row["result"], "ok", row["details"])
                            if row["operation"].startswith("query_"):
                                self.assertEqual(row["assistant_status"], "answered")
                                self.assertEqual(row["assistant_degraded"], "True")
                    for operation in {row["operation"] for row in rows}:
                        samples = [row for row in rows if row["operation"] == operation]
                        self.assertEqual(len(samples), 4)
                        self.assertEqual({int(row["iteration"]) for row in samples}, {1, 2})
                    for row in rows:
                        self.assertGreaterEqual(float(row["elapsed_ms"]), 0)
                        self.assertIn(int(row["http_status"]), (200, 201, 302))
        self.assertEqual((app.config["DATABASE"], app.config["TESTING"]), previous_config)

    def test_setup_failure_is_recorded_and_restores_config(self):
        previous_config = app.config["DATABASE"], app.config["TESTING"]
        with tempfile.TemporaryDirectory() as temp:
            with patch("benchmarks.runner.operations", side_effect=RuntimeError("test failure")):
                self.assertFalse(run_benchmarks([21], 1, temp))
            with (Path(temp) / "errors.csv").open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(rows[0]["database_size"], "21")
            self.assertIn("test failure", rows[0]["details"])
        self.assertEqual((app.config["DATABASE"], app.config["TESTING"]), previous_config)

    def test_operation_failure_is_reported_and_next_operation_runs(self):
        def broken():
            raise RuntimeError("request failed")

        def good():
            return app.response_class("ok", status=200)

        ops = [("availability", "broken", broken, 200, None),
               ("availability", "good", good, 200, None)]
        with tempfile.TemporaryDirectory() as temp:
            with patch("benchmarks.runner.operations", return_value=ops):
                self.assertFalse(run_benchmarks([21], 1, temp))
            with (Path(temp) / "availability.csv").open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
        self.assertEqual([(r["operation"], r["iteration"], r["result"]) for r in rows],
                         [("broken", "0", "error"), ("broken", "1", "error"),
                          ("good", "1", "ok")])
        self.assertIn("request failed", rows[0]["details"])


if __name__ == "__main__":
    unittest.main()
