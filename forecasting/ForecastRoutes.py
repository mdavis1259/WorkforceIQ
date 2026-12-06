"""Routes for the Forecasting module.

Routes handle requests and responses; forecasting logic and database access
live in ForecastService.py and ForecastRepository.py.

Pages (HTML)
    GET/POST  /forecast              managers; view or select a forecast period
    POST      /forecast/update       managers; update projected sales
    POST      /forecast/recalculate  managers; recalculate draft forecasts
    GET/POST  /forecast/approve      managers; approve a forecast

API (JSON)
    POST  /api/forecasts/submit    managers; historical data upload (not implemented)
    POST  /api/forecasts/generate  managers; generate forecasts
    GET   /api/forecasts?from=&to  managers; retrieve forecasts (from and to are optional)

Authenticated POST/PUT/PATCH/DELETE requests require a CSRF token in the
X-CSRF-Token header or a csrf_token form field.
"""

import uuid
import hmac
import secrets
from datetime import (datetime, timedelta)
from flask import (jsonify, render_template, redirect, request, session, url_for, Blueprint, flash)
from flask_login import (login_required, current_user)
from functools import wraps
from database.connection import get_db_connection
from forecasting.ForecastRepository import ForecastRepository
from forecasting.ForecastService import ForecastService
from dataclasses import asdict
from shared.exceptions import InsufficientHistoryError, ValidationError


forecasting_bp = Blueprint(
    "forecast",
    __name__,
    template_folder="templates"
)

@forecasting_bp.errorhandler(InsufficientHistoryError)
def handle_insufficient_history(error):

    return api_error(
        422,
        "INSUFFICIENT_HISTORY",
        "Not enough data to process the request."
    )

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

    return session["csrf_token"]

def csrf_is_valid():
    expected = session.get("csrf_token", "")

    sent = (
        request.headers.get("X-CSRF-Token")
        or request.form.get("csrf_token", "")
    )

    return(
        bool(expected)
        and hmac.compare_digest(
            sent.encode(),
            expected.encode()
        )
    )

@forecasting_bp.app_context_processor
def add_csrf_token_to_templates():
    return {"csrf_token": csrf_token }

@forecasting_bp.before_request
def check_access():

    if not current_user.is_authenticated:
        return
    if (
        request.method
        in ("POST", "PUT", "PATCH", "DELETE")
        and not csrf_is_valid()
    ):

        return api_error(
            403,
            "CSRF_FAILED",
            "Missing or invalid CSRF token."
        )

def manager_required(view):

    @wraps(view)
    def wrapper(*args, **kwargs):

        if current_user.system_role_id < 2:
            return jsonify({
                "error": {
                    "code": "FORBIDDEN",
                    "message": "You do not have permission to do that."
                }
            }), 403

        return view(*args, **kwargs)

    return wrapper

def api_error(
        status,
        code,
        message,
        details=None
):
    error = {
        "code": code,
        "message": message,
        "request_id": uuid.uuid4().hex[:8]
    }

    if details is not None:
        error["details"] = details

    return jsonify({
        "error": error
    }), status

def _forecast_validation_error(error):
    message = str(error)
    if message == "horizon_days must be between 1 and 28.":
        details = [{
            "field": "horizon_days",
            "issue": "must be between 1 and 28."
        }]
    elif message == "sales_per_labor_hour_goal must be greater than 0.":
        details = [{
            "field": "sales_per_labor_hour_goal",
            "issue": "must be greater than 0."
        }]
    elif message.startswith("Invalid isoformat string:"):
        details = [{
            "field": "start_date",
            "issue": "must be a valid ISO date."
        }]
    else:
        details = [{
            "field": "forecast",
            "issue": message or "contains invalid data."
        }]
    return ValidationError(details)

def _build_forecast_service():
    conn = get_db_connection()
    repository = ForecastRepository(conn)
    service = ForecastService(repository)

    return service, conn

@forecasting_bp.route("/forecast", methods=["GET", "POST"])
@login_required
@manager_required
def forecast():

    if request.method == "POST":
        week_start = request.form["week_start"]

        return redirect(url_for("forecast.forecast", week_start=week_start))

    conn = None

    try:
        service, conn = _build_forecast_service()

        selected_week_start = request.args.get("week_start")
        labor_percent = session.get("labor_percent")
        uncertainty = session.get("uncertainty")

        # First visit to page
        if not selected_week_start:
            forecasts = []

            return render_template("forecast.html", forecasts=forecasts, selected_week_start="", labor_percent=labor_percent, uncertainty=uncertainty)

        # Retrieve selected forecast period
        try:
            start_date = datetime.strptime(selected_week_start, "%Y-%m-%d")
        except ValueError:
            error = ValidationError([{
                "field": "week_start",
                "issue": "must be a date in YYYY-MM-DD format."
            }])
            return str(error), 400

        end_date = (start_date + timedelta(days=13)).strftime("%Y-%m-%d")

        forecasts = service.get_range(selected_week_start, end_date)

        expected_days = 14

        try:
            if len(forecasts) < expected_days:
                service.generate_forecast(selected_week_start, labor_percent=labor_percent or 18.0, uncertainty=uncertainty or 1.0)
                forecasts = service.get_range(selected_week_start, end_date)
        except ValueError as error:
            return str(_forecast_validation_error(error)), 400

        return render_template("forecast.html", forecasts=forecasts, selected_week_start=selected_week_start, labor_percent=labor_percent, uncertainty=uncertainty)

    finally:
        if conn:
            conn.close()

@forecasting_bp.route("/forecast/update", methods=["POST"])
@login_required
@manager_required
def update_forecast():

    conn = None

    try:
        service, conn = _build_forecast_service()

        try:
            forecast_id = int(request.form["forecast_id"])
        except ValueError:
            error = ValidationError([{
                "field": "forecast_id",
                "issue": "must be a whole number."
            }])
            return str(error), 400

        try:
            projected_sales = float(request.form["projected_sales"])
        except ValueError:
            error = ValidationError([{
                "field": "projected_sales",
                "issue": "must be a number."
            }])
            return str(error), 400

        try:
            labor_percent = float(request.form.get("labor_percent") or 18.0)
        except ValueError:
            error = ValidationError([{
                "field": "labor_percent",
                "issue": "must be a number."
            }])
            return str(error), 400

        try:
            uncertainty = float(request.form["uncertainty"])
        except ValueError:
            error = ValidationError([{
                "field": "uncertainty",
                "issue": "must be a number."
            }])

        service.update_forecast(forecast_id, projected_sales, labor_percent, uncertainty)
    
    finally:
        conn.close()

    return redirect(
        url_for("forecast.forecast", week_start=request.form["week_start"])
    )

@forecasting_bp.route("/forecast/recalculate", methods=["POST"])
@login_required
@manager_required
def recalculate_forecast():
    try:
        labor_percent = float(request.form["labor_percent"])
    except ValueError:
        error = ValidationError([{
            "field": "labor_percent",
            "issue": "must be a number."
        }])
        return str(error), 400

    try:
        uncertainty = float(request.form["uncertainty"])
    except ValueError:
        error = ValidationError([{
            "field": "uncertainty",
            "issue": "must be a number."
        }])
        return str(error), 400

    conn = None

    try:
        service, conn = _build_forecast_service()

        service.recalculate_draft_forecasts(
            labor_percent=labor_percent,
            uncertainty=uncertainty,
        )

        session["labor_percent"] = labor_percent
        session["uncertainty"] = uncertainty


    finally:
        if conn:
            conn.close()

    return redirect(url_for("forecast.forecast", week_start=request.form.get("week_start")))

@forecasting_bp.route(
    "/forecast/approve",
    methods=["GET", "POST"]
)
@login_required
@manager_required
def approve_forecast():

    conn = None

    try:
        service, conn = _build_forecast_service()

        forecast_id = request.form.get("forecast_id")

        if not forecast_id or forecast_id == "None":
            error = ValidationError([{
                "field": "forecast_id",
                "issue": "is required."
            }])
            return str(error), 400

        try:
            forecast_id = int(forecast_id)
            service.approve_forecast(forecast_id)
        except ValueError:
            error = ValidationError([{
                "field": "forecast_id",
                "issue": "must be a whole number."
            }])
            return str(error), 400
        except ValidationError as error:
            return str(error), 400

        
    finally:
        if conn:
            conn.close()

    return redirect(url_for("forecast.forecast", week_start=request.form["week_start"]))

@forecasting_bp.route(
    "/api/forecasts/submit", methods=["POST"]
)
@login_required
@manager_required
def submit_historical_data():
    """ Allows the user to upload historical data in CSV format (Future Release Feature)"""
    if "file" not in request.files:
        return api_error(
            400,
            "MISSING_FILE",
            "CSV file is required."
        )

    file = request.files["file"]

    if file.filename == "":
        return api_error(
            400,
            "MISSING_FILE",
            "CSV file is required."
        )

    conn = None

    try:
        service, conn = _build_forecast_service()

        result = service.import_historical_data(request.files["file"])

        flash(f"{result['status'].upper()}. Historical demand data imported. ({result['rows_inserted']} records)", "success")

        return redirect(
            url_for(
                "forecast.forecast", 
                week_start=request.form.get("week_start")
            )
        )
    except ValidationError as error:
        return api_error(
            400,
            "VALIDATION_ERROR",
            str(error),
            error.details
        )
    finally:
        if conn:
            conn.close()

@forecasting_bp.route(
    "/api/forecasts/generate", methods=["POST"]
)
@login_required
@manager_required
def generate_forecast_api():
    conn = None

    try:
        service, conn = _build_forecast_service()

        try:
            forecasts = service.generate(request.get_json())
        except ValueError as error:
            validation_error = _forecast_validation_error(error)
            return api_error(
                400,
                "VALIDATION_ERROR",
                str(validation_error),
                validation_error.details
            )

        return jsonify([
            asdict(forecast)
            for forecast in forecasts
        ]), 201

    finally:
        if conn:
            conn.close()

@forecasting_bp.route(
    "/api/forecasts", methods=["GET"]
)
@login_required
@manager_required
def get_forecasts():

    conn = None

    try:
        service, conn = _build_forecast_service()

        start_date = request.args.get("from")
        end_date = request.args.get("to")

        forecasts = service.get_range(start_date, end_date)

        return jsonify([
            asdict(forecast)
            for forecast in forecasts
        ]), 200

    finally:
        if conn:
            conn.close()
