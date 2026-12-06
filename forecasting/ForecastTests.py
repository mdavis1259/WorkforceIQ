"""
Forecast Module Tests

Validates the ForecastService business logic and forecasting
workflow used by WorkforceIQ.

Tests verify:

- 14-day forecast generation
- Forecast date generation
- Uncertainty range calculations
- Labor budget calculations
- Forecast structure integrity
"""

import unittest
import os
import sqlite3
import tempfile
from dataclasses import fields
from forecasting.ForecastRepository import ForecastRepository
from forecasting.ForecastService import ForecastService
from shared.exceptions import InsufficientHistoryError

class MockForecastRepository:
    """
    Mock repository used to isolate ForecastService
    from the database during unit testing.
    """

    def __init__(self):
        self.saved_forecasts = []
        self.commits = 0
        self.rollbacks = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def get_demand_history(self):
        history = []

        for i in range(56):
            history.append({ "sales_amount": 4500 + (i * 10) })

        return history

    def clear_forecasts(self):
        self.saved_forecasts = []

    def get_forecast_by_date(self, forecast_date):
        return None

    def get_forecasts_from_date(self, start_date):
        return self.saved_forecasts

    def save_forecast(
            self,
            forecast_date,
            projected_sales,
            projected_sales_low,
            projected_sales_high,
            required_labor_hours,
            labor_budget,
            labor_percent,
            uncertainty,
            status="Draft",
            commit=True,
    ):
        self.saved_forecasts.append({
            "forecast_date": forecast_date,
            "projected_sales": projected_sales,
            "projected_sales_low": projected_sales_low,
            "projected_sales_high": projected_sales_high,
            "labor_budget": labor_budget,
            "status": "Draft"
        })


class ForecastServiceTests(unittest.TestCase):

    def setUp(self):
        repository = MockForecastRepository()
        self.service = ForecastService(repository)

    def test_generate_two_week_forecast_returns_14_days(self):
        """
        ForecastService should generate
        exactly 14 forecast records.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertEqual(len(forecasts), 14)

    def test_forecast_contains_dates(self):
        """
        Each forecast should contain
        a forecast date.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertTrue(
            hasattr(forecasts[0], "forecast_date")
        )

    def test_forecast_contains_projected_sales(self):
        """
        Each forecast should contain
        projected sales.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertTrue(
            hasattr(forecasts[0], "projected_sales")
        )

    def test_forecast_contains_uncertainty_values(self):
        """
        Each forecast should contain
        upper and lower uncertainty bounds.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertTrue(
            hasattr(forecasts[0], "projected_sales_low")
        )

        self.assertTrue(
            hasattr(forecasts[0], "projected_sales_high")
        )

    def test_low_estimate_is_less_than_prediction(self):
        """
        Lower forecast bound should be
        less than projected sales.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertLess(
            forecasts[0].projected_sales_low,
            forecasts[0].projected_sales
        )

    def test_high_estimate_is_greater_than_prediction(self):
        """
        Upper forecast bound should be
        greater than projected sales.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertGreater(
            forecasts[0].projected_sales_high,
            forecasts[0].projected_sales
        )

    def test_forecast_contains_labor_budget(self):
        """
        Forecast should include
        projected labor budget.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertTrue(
            hasattr(forecasts[0], "labor_budget")
        )

    def test_labor_budget_is_positive(self):
        """
        Labor budget should always
        be greater than zero.
        """

        forecasts = self.service.generate_draft_forecast()

        self.assertGreater(
            forecasts[0].labor_budget,
            0
        )

    def test_all_forecasts_have_same_structure(self):
        """
        Every generated forecast should
        contain the expected fields.
        """

        forecasts = self.service.generate_draft_forecast()

        required_fields = {
            "forecast_date",
            "projected_sales",
            "projected_sales_low",
            "projected_sales_high",
            "labor_budget",
            "status",
        }

        for forecast in forecasts:

            forecast_fields = {
                field.name
                for field in fields(forecast)
            }

            self.assertTrue(required_fields.issubset(forecast_fields))

    def test_forecasts_are_persisted(self):

        class MockForecastRepository:

            def __init__(self):
                self.saved = []
                self.commits = 0
                self.rollbacks = 0

            def commit(self):
                self.commits += 1

            def rollback(self):
                self.rollbacks += 1

            def get_forecast_by_date(self, forecast_date):
                return None


            def get_demand_history(self):
                history = []

                for i in range(56):
                    history.append({ "sales_amount": 4500 + (i * 10) })

                return history

            def clear_forecasts(self):
                self.saved = []

            def save_forecast(
                self,
                forecast_date,
                projected_sales,
                projected_sales_low,
                projected_sales_high,
                required_labor_hours,
                labor_budget,
                labor_percent,
                uncertainty,
                status="Draft",
                commit=True,
            ):
                self.saved.append(
                    forecast_date
                )

        repository = MockForecastRepository()

        service = ForecastService(repository)

        service.generate_draft_forecast()

        self.assertEqual(
            len(repository.saved),
            14
        )

    def test_insufficient_history_raises_error(self):
        class MockForecastRepository:
            def commit(self):
                pass

            def rollback(self):
                pass

            def get_demand_history(self):
                return [{ "sales_amount": 4500}] * 10

        service = ForecastService(MockForecastRepository())

        with self.assertRaises(
            InsufficientHistoryError
        ):
            service.generate_draft_forecast()


class ForecastTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_directory.name, "forecast.db")
        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(
            """
            CREATE TABLE DemandHistory (
                demand_id INTEGER PRIMARY KEY,
                demand_date TEXT NOT NULL,
                sales_amount REAL NOT NULL
            );
            CREATE TABLE Forecasts (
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
            """
        )
        self.connection.executemany(
            "INSERT INTO DemandHistory(demand_date, sales_amount) VALUES (?, ?)",
            [(f"2026-01-{(index % 28) + 1:02d}", 4500 + index * 10)
             for index in range(56)],
        )
        self.connection.commit()
        self.service = ForecastService(ForecastRepository(self.connection))

    def tearDown(self):
        self.connection.close()
        self.temp_directory.cleanup()

    def test_generate_forecast_rolls_back_earlier_inserts_on_later_error(self):
        self.connection.execute(
            """
            CREATE TRIGGER reject_second_forecast
            BEFORE INSERT ON Forecasts
            WHEN NEW.forecast_date = '2026-12-05'
            BEGIN
                SELECT RAISE(ABORT, 'Simulated database error');
            END;
            """
        )
        self.connection.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.service.generate_forecast(
                start_date="2026-12-04",
                horizon_days=3,
            )

        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM Forecasts").fetchone()[0],
            0,
        )

    def test_recalculate_draft_forecasts_restores_old_rows_on_generation_error(self):
        self.connection.execute(
            """
            INSERT INTO Forecasts (
                forecast_date, projected_sales, projected_sales_low,
                projected_sales_high, required_labor_hours, labor_budget,
                status
            ) VALUES ('2026-11-01', 100, 90, 110, 2, 18, 'Draft')
            """
        )
        self.connection.execute(
            """
            CREATE TRIGGER reject_forecast_insert
            BEFORE INSERT ON Forecasts
            BEGIN
                SELECT RAISE(ABORT, 'Simulated database error');
            END;
            """
        )
        self.connection.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.service.recalculate_draft_forecasts(18.0, 1.0)

        rows = self.connection.execute(
            "SELECT forecast_date, projected_sales, status FROM Forecasts"
        ).fetchall()
        self.assertEqual(
            [tuple(row) for row in rows],
            [("2026-11-01", 100.0, "Draft")],
        )


if __name__ == "__main__":
    unittest.main()