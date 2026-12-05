import numpy as np
import csv
import io
from sklearn.linear_model import LinearRegression
from datetime import date, datetime, timedelta
from forecasting.Forecast import Forecast
from shared.exceptions import InsufficientHistoryError, ValidationError


class ForecastService:

    def __init__(self, repository):
        self.repository = repository

    def generate(self, data):
        return self.generate_forecast(
            start_date=data.get("start_date"),
            horizon_days=data.get("horizon_days", 14),
            sales_per_labor_hour_goal=data.get("sales_per_labor_hour_goal", 55.0),
            labor_percent=data.get("labor_percent", 18.0),
            uncertainty=data.get("uncertainty", 1.0)
        )

    def generate_forecast(self, start_date=None, horizon_days=14, sales_per_labor_hour_goal=55.0, labor_percent=18.0, uncertainty=1.0):
        try:
            forecasts = self._generate_forecast(
                start_date=start_date,
                horizon_days=horizon_days,
                sales_per_labor_hour_goal=sales_per_labor_hour_goal,
                labor_percent=labor_percent,
                uncertainty=uncertainty,
            )
            self.repository.commit()
            return forecasts
        except Exception:
            self.repository.rollback()
            raise

    def _generate_forecast(self, start_date, horizon_days, sales_per_labor_hour_goal, labor_percent, uncertainty):
        """
        Generate a staffing forecast
        using historical demand data.
        """
        if horizon_days < 1 or horizon_days > 28:
            raise ValueError("horizon_days must be between 1 and 28.")

        if sales_per_labor_hour_goal <= 0:
            raise ValueError("sales_per_labor_hour_goal must be greater than 0.")

        if start_date:
            base_date = datetime.fromisoformat(start_date).date()
        
        else:

            base_date = date.today()
           
        end_date = (base_date + timedelta(days=horizon_days - 1)).isoformat()            
        
        
        history = self.repository.get_demand_history()

        if len(history) < 56:
            raise InsufficientHistoryError(
                "At least 8 weeks of demand history is required."
            )

        sales = [row["sales_amount"] for row in history]

        days = np.arange(1, len(sales) + 1).reshape(-1, 1)

        model = LinearRegression()
        model.fit(days, sales)

        standard_deviation = np.std(sales)

        forecasts = []

        for offset in range(horizon_days):
            forecast_date = (
                base_date +
                timedelta(days=offset)
            ).isoformat()

            existing = self.repository.get_forecast_by_date(forecast_date)

            if existing:
                forecasts.append(existing)
                continue

            forecast_day = len(sales) + offset + 1
            
            prediction = float(
                model.predict([[forecast_day]])[0]
            )

            labor_budget = round(
                prediction * (labor_percent / 100),
                2
            )

            required_labor_hours = self.calculate_required_labor_hours(prediction, sales_per_labor_hour_goal)

            forecast_id = self.repository.save_forecast(
                forecast_date,
                round(prediction, 2),
                round(
                    prediction - (standard_deviation * uncertainty),
                    2
                ),
                round(
                    prediction + (standard_deviation * uncertainty),
                    2
                ),
                required_labor_hours,
                labor_budget,
                labor_percent,
                uncertainty,
                "Draft",
                commit=False,
            )

            forecasts.append(
                Forecast(
                    forecast_id=forecast_id,
                    forecast_date=forecast_date,
                    projected_sales=round(prediction, 2),
                    projected_sales_low=round(prediction - (standard_deviation * uncertainty), 2),
                    projected_sales_high=round(prediction + (standard_deviation * uncertainty), 2),
                    required_labor_hours=required_labor_hours,
                    labor_budget=labor_budget,
                    labor_percent=labor_percent,
                    uncertainty=uncertainty,
                    status="Draft"
                )
            )

        return forecasts

    def generate_draft_forecast(self, labor_percent=18.0, uncertainty=1.0):
        return self.generate({ "labor_percent": labor_percent, "uncertainty": uncertainty })
    
    def get_forecasts(self):
        return self.repository.get_forecasts()

    def get_range(self, start_date, end_date):
        return self.repository.get_range(start_date, end_date)

    def get_forecast_summary(self, start_date, end_date):
        forecasts = self.get_range(start_date, end_date)

        if not forecasts:
            return {
                "projected_sales": 0,
                "required_labor_hours": 0,
                "labor_budget": 0,
                "labor_percent": 18,
                "uncertainty": 1.0,
                "status": "missing"
            }      

        statuses = [forecast.status for forecast in forecasts]

        if all(status == "Approved" for status in statuses):
            status = "approved"
        elif any(status == "Approved" for status in statuses):
            status = "partial"
        else:
            status = "missing"

        return {
            "projected_sales": round(sum(forecast.projected_sales for forecast in forecasts)),
            "required_labor_hours": round(sum(forecast.required_labor_hours for forecast in forecasts)),
            "labor_budget": round(sum(forecast.labor_budget for forecast in forecasts)),
            "status": status
        }

    def update_forecast(self, forecast_id, projected_sales, labor_percent=18.0, uncertainty=1.0):

        labor_budget = round(projected_sales * (labor_percent / 100), 2)

        history = self.repository.get_demand_history()
        sales = [row["sales_amount"] for row in history]
        standard_deviation = np.std(sales)
        
        projected_sales_high = round(projected_sales + (standard_deviation * uncertainty), 2)
        projected_sales_low = round(projected_sales - (standard_deviation * uncertainty), 2)

        self.repository.update_forecast(forecast_id, projected_sales, labor_budget, projected_sales_low, projected_sales_high)

    def approve_forecast(self, forecast_id):

        if not forecast_id or forecast_id == "None":
            raise ValidationError([{
                "field": "forecast_id",
                "issue": "Forecast ID must be a valid number."
            }])

        forecast_id = int(forecast_id)

        self.repository.approve_forecast(forecast_id)

    def update_draft_forecasts(self, labor_percent, uncertainty):

        self.repository.delete_draft_forecasts()
        self.repository.recalculate_draft_forecasts(labor_percent, uncertainty)

    def recalculate_draft_forecasts(self, labor_percent, uncertainty):
        try:
            self.repository.delete_draft_forecasts(commit=False)
        except Exception:
            self.repository.rollback()
            raise
        return self.generate_draft_forecast(labor_percent=labor_percent, uncertainty=uncertainty)

    def calculate_required_labor_hours(self, projected_sales, sales_per_labor_hour_goal):
        if sales_per_labor_hour_goal <= 0:
            raise ValueError("sales_per_labor_hour_goal must be greater than 0.")
        
        return round(projected_sales / sales_per_labor_hour_goal, 2)

    def get_model_quality(self):
        history = self.repository.get_demand_history()

        return {
            "history_points": len(history),
            "minimum_required": 56,
            "model_type": "LinearRegression",
            "sufficient_history": len(history) >= 56
        }

    def import_historical_data(self, uploaded_file):

        reader = csv.DictReader(io.StringIO(uploaded_file.read().decode("utf-8")))

        required_headers = {
            "demand_date",
            "sales_amount"
        }

        if not required_headers.issubset(reader.fieldnames or []):
            raise ValidationError([{
                "field": "file",
                "issue": "CSV must contain demand_date and sales_amount columns."
            }])

        inserted = 0

        try:

            for row in reader:

                demand_date = row.get("demand_date")

                if not demand_date:
                    raise ValidationError([{
                        "field": "demand_date",
                        "issue": "Demand date is required."
                    }])

                try:
                    datetime.fromisoformat(demand_date)
                except ValueError:
                    raise ValidationError([{
                        "field": "demand_date",
                        "issue": "Must be a valid ISO date."
                    }])

                sales_amount = row.get("sales_amount")

                if not sales_amount:
                    raise ValidationError([{
                        "field": "sales_amount",
                        "issue": "Sales amount is required."
                    }])

                try:
                    sales_amount = float(sales_amount)
                except ValueError:
                    raise ValidationError([{
                        "field": "sales_amount",
                        "issue": "Must be numeric."
                    }])

                if sales_amount < 0:
                    raise ValidationError([{
                        "field": "sales_amount",
                        "issue": "Must be greater than or equal to 0."
                    }])
                
                self.repository.add_demand_history(demand_date, sales_amount, commit=False)

                inserted += 1

                if inserted == 0:
                    raise ValidationError([{
                        "field": "file",
                        "issue": "CSV contains no data rows."
                    }])

            self.repository.commit()

            return {
                "status": "success",
                "rows_inserted": inserted
            }

        except Exception:
            self.repository.rollback()
            raise
