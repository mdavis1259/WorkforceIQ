"""BudgetReader: read-only weekly labor cost versus labor budget.

Reads the saved schedule and projected labor cost from SchedulingService and
the labor budget from ForecastService. It never writes. Only totals are
returned, never an individual employee's hourly rate.
"""
from datetime import date, timedelta


class BudgetReader:
    def __init__(self, load_schedule, load_assignments, load_forecasts,
                 projected_cost, forecast_summary):
        self._schedule = load_schedule        # (week_start) -> row or None
        self._assignments = load_assignments  # (schedule_id) -> rows
        self._forecasts = load_forecasts      # (start, end) -> Forecast list
        self._projected_cost = projected_cost  # assignments -> cost
        self._forecast_summary = forecast_summary  # (start, end) -> summary

    def weekly_budget(self, week_start):
        """Return None if no schedule exists for that week, otherwise a dict
        with per-day cost and budget, week totals, and within_budget
        (None when the forecast budget is missing for a staffed day)."""
        start = date.fromisoformat(week_start)
        schedule = self._schedule(start.isoformat())
        if not schedule:
            monday = start - timedelta(days=start.weekday())
            if monday != start:
                start = monday
                schedule = self._schedule(start.isoformat())
        if not schedule:
            return None

        days = [(start + timedelta(days=n)).isoformat() for n in range(7)]
        assignments = [assignment for assignment in
                       self._assignments(schedule["schedule_id"])
                       if assignment.schedule_date in days]
        by_day = {}
        for assignment in assignments:
            by_day.setdefault(assignment.schedule_date, []).append(assignment)
        cost = {day: self._projected_cost(day_assignments)
                for day, day_assignments in by_day.items()}

        forecasts = {f.forecast_date: f
                     for f in self._forecasts(days[0], days[-1])}
        rows, missing = [], []
        for day in days:
            budget = forecasts[day].labor_budget if day in forecasts else None
            if day not in cost and budget is None:
                continue
            if day in cost and budget is None:
                missing.append(day)
            spent = cost.get(day, 0.0)
            rows.append({
                "date": day,
                "labor_cost": spent,
                "labor_budget": budget,
                "variance": None if budget is None
                else round(budget - spent, 2),
            })

        total_cost = round(self._projected_cost(assignments), 2)
        total_budget = self._forecast_summary(days[0], days[-1])["labor_budget"]
        judged = bool(assignments) and not missing and any(
            r["labor_budget"] is not None for r in rows)
        return {
            "week_start": start.isoformat(),
            "has_assignments": bool(assignments),
            "days": rows,
            "projected_labor_cost": total_cost,
            "labor_budget": total_budget,
            "within_budget": (total_cost <= total_budget) if judged else None,
            "missing_forecast_days": missing,
            "draft_forecast": any(
                getattr(forecasts[r["date"]], "status", "") != "Approved"
                for r in rows if r["date"] in forecasts),
        }


def build_default_budget():
    """Wire BudgetReader to the real services. Needs a Flask app context."""
    from database.connection import get_db_connection
    from employee_management.EmployeeRepository import EmployeeRepository
    from employee_management.EmployeeService import EmployeeService
    from forecasting.ForecastRepository import ForecastRepository
    from forecasting.ForecastService import ForecastService
    from scheduling.SchedulingRepository import SchedulingRepository
    from scheduling.SchedulingService import SchedulingService
    from availability.AvailabilityRepository import AvailabilityRepository
    from availability.AvailabilityService import AvailabilityService

    def with_service(call):
        connection = get_db_connection()
        try:
            employees = EmployeeService(EmployeeRepository(connection))
            forecasting = ForecastService(ForecastRepository(connection))
            availability = AvailabilityService(
                AvailabilityRepository(connection), employees)
            scheduling = SchedulingService(
                SchedulingRepository(connection), employees, forecasting,
                availability)
            return call(scheduling, forecasting)
        finally:
            connection.close()

    return BudgetReader(
        load_schedule=lambda w: with_service(lambda s, f: s.get_week(w)),
        load_assignments=lambda sid: with_service(
            lambda s, f: s.get_shift_assignments(sid)),
        load_forecasts=lambda a, b: with_service(
            lambda s, f: f.get_range(a, b)),
        projected_cost=lambda assignments: with_service(
            lambda s, f: s.get_projected_labor_cost(assignments)),
        forecast_summary=lambda a, b: with_service(
            lambda s, f: f.get_forecast_summary(a, b)),
    )
