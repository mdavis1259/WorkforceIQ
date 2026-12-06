"""Routes for the Scheduling module.

Routes handle requests and responses; scheduling logic and database access
live in SchedulingService.py and SchedulingRepository.py.

Pages (HTML)
    GET   /schedule                                      signed-in users; schedule workbench
    POST  /schedule/generate                             signed-in users; generate a schedule
    GET   /shift_management                              managers; manage shifts and staffing
    POST  /shift_management/workdays                     managers; update active workdays
    POST  /shift_management/create_shift                 managers; create a shift
    POST  /shift_management/delete_shift/<shift_id>      managers; delete a shift
    POST  /shift_management/update_shift/<shift_id>      managers; update a shift
    POST  /shift_management/create_staffing_requirement  managers; create staffing requirements
    POST  /shift_management/delete_staffing_requirement  managers; delete a staffing requirement
    POST  /shift_management/update_staffing_requirement  managers; update a staffing requirement

API (JSON)
    POST    /api/schedules/generate                          managers; generate a draft
    GET     /api/schedules                                   signed-in users; get a week
    GET     /api/schedules/events                            signed-in users; get calendar events
    GET     /api/schedules/shifts/<shift_id>                 signed-in users; get shift details
    POST    /api/schedules/shifts/<shift_id>/assignments     managers; save shift assignments
    POST    /api/schedules/assignments                       managers; add an assignment
    PUT     /api/schedules/assignments/<assignment_id>       managers; update an assignment
    DELETE  /api/schedules/assignments/<assignment_id>       managers; remove an assignment
    GET     /api/schedules/cost                              managers; compare cost to budget
    POST    /api/schedules/approve                           managers; approve a week

Authenticated POST/PUT/PATCH/DELETE requests require a CSRF token in the
X-CSRF-Token header or a csrf_token form field.
"""

from flask import (
    Blueprint,
    jsonify,
    render_template,
    request,
    redirect,
    session,
    url_for
)
import uuid
import secrets
import hmac
from dataclasses import asdict
from datetime import (date, datetime, timedelta)
from flask_login import (login_required, current_user)
from functools import wraps
from database.connection import get_db_connection
from employee_management.EmployeeService import EmployeeService
from employee_management.EmployeeRepository import EmployeeRepository
from scheduling.SchedulingRepository import SchedulingRepository
from scheduling.SchedulingService import SchedulingService
from availability.AvailabilityService import AvailabilityService
from forecasting.ForecastRepository import ForecastRepository
from forecasting.ForecastService import ForecastService
from availability.AvailabilityRepository import AvailabilityRepository
from availability.AvailabilityService import AvailabilityService
from shared.exceptions import (ValidationError, ForecastMissingError, RuleViolationError)


scheduling_bp = Blueprint("scheduling",
    __name__,
    template_folder="templates"
)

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

@scheduling_bp.errorhandler(ForecastMissingError)
def handle_forecast_missing(error):

    return api_error(
        404,
        "FORECAST_MISSING",
        "One or more approved forecasts is missing."
    )

@scheduling_bp.errorhandler(RuleViolationError)
def handle_rule_violation(error):

    return api_error(
        409,
        "RULE_VIOLATION",
        str(error),
        error.details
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

@scheduling_bp.app_context_processor
def add_csrf_token_to_templates():
    return {"csrf_token": csrf_token }

@scheduling_bp.before_request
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
            return api_error(
                403,
                "FORBIDDEN",
                "You do not have permission to do that."
            )

        return view(*args, **kwargs)

    return wrapper

def _build_scheduling_service():

    # Establish database connection
    conn = get_db_connection()

    # Instantiate repositories for service instantiation
    scheduling_repository = SchedulingRepository(conn)
    employee_repository = EmployeeRepository(conn)
    availability_repository = AvailabilityRepository(conn)
    forecasting_repository = ForecastRepository(conn)

    employee_service = EmployeeService(employee_repository)
    forecasting_service = ForecastService(forecasting_repository)
    availability_service = AvailabilityService(availability_repository, employee_service)

    service = SchedulingService(
        scheduling_repository,
        employee_service,
        forecasting_service,
        availability_service
    ) 

    return service, conn

# Generate a draft schedule for a week
@scheduling_bp.route("/api/schedules/generate", methods=["POST"])
@login_required
@manager_required
def generate_week():

    service, conn = _build_scheduling_service()
    
    try:
        payload = request.get_json()
    
        week_start = payload["week_start"]

        schedule, summary = service.generate_week(week_start)
    
        return jsonify({
            "schedule_id": schedule.schedule_id,
            "summary": summary
        })
    
    finally:
        conn.close()

@scheduling_bp.route("/schedule/generate", methods=["POST"])
@login_required
def generate_schedule():

    service, conn = _build_scheduling_service()

    try:

        week_start = request.form["week_start"]

        schedule, summary = service.generate_week(week_start)

        assignments = service.get_shift_assignments(schedule["schedule_id"])

        return render_template(
            "schedule.html", 
            schedule=schedule, 
            assignments=assignments,
            summary=summary
        )
    
    finally:
        if conn:
            conn.close()

@scheduling_bp.route("/api/schedules/events", methods=["GET"])
@login_required
def get_schedule_events():

    schedule_id = request.args.get("schedule_id", type=int)

    service, conn = _build_scheduling_service()

    try:

        events = service.get_schedule_events(schedule_id)

        return jsonify(events)
    
    finally:
        conn.close()

@scheduling_bp.route("/schedule")
@login_required
def schedule_workbench():

    service, conn = _build_scheduling_service()

    try:

        schedule = None
        assignments = []
        open_slots = None
        projected_labor_cost = None

        summary = {
            "requirements_processed": 0,
            "employees_considered": 0,
            "employees_assigned": 0,
            "unfilled_requirements": 0,
            "requirements": []
        }

        # TODO: Rebuilding route
        forecast_status = "missing"

        today = datetime.today().date().isoformat()

        week_start = request.args.get("week_start")

        forecast_summary = {
            "projected_sales": 0,
            "required_labor_hours": 0,
            "labor_budget": 0
        }

        schedule_summary = {
            "status": "Missing",
            "unfilled_slots": 0,
            "projected_labor_cost": 0,
            "labor_budget": 0,
            "variance": 0,
            "within_budget": True
        }

        if week_start:
            week_start_date = datetime.fromisoformat(week_start).date()
            week_end = (week_start_date + timedelta(days=6)).isoformat()

            forecast_summary = service.forecasting_service.get_forecast_summary(week_start, week_end)
            forecast_status = forecast_summary["status"]

            schedule = service.get_week(week_start)

            if schedule:

                assignments = service.get_shift_assignments(schedule["schedule_id"])
                
                schedule_summary = service.get_schedule_summary(schedule["schedule_id"])
                

            else:

                schedule_summary = {
                    "status": "Missing",
                    "unfilled_slots": 0,
                    "projected_labor_cost": 0,
                    "labor_budget": 0,
                    "variance": 0,
                    "within_budget": True
                }

        return render_template("schedule_ui.html", schedule=schedule, schedule_summary=schedule_summary, assignments=assignments, forecast_summary=forecast_summary, forecast_status=forecast_status, week_start=week_start, today=today, can_manage_schedule=(current_user.system_role_id >= 2))
    
    finally:
        if conn:
            conn.close()

# Get the schedule for a week
@scheduling_bp.route("/api/schedules", methods=["GET"])
@login_required
def get_week():

    service, conn = _build_scheduling_service()
    
    try:
        week_start = request.args.get("week_start")
    
        if not week_start:
            raise ValidationError([
                {
                    "field": "week_start",
                    "issue": "required"
                }
            ])
    
        schedule = service.get_week(week_start)

        if schedule is None:
            return api_error(
                404,
                "SCHEDULE_NOT_FOUND",
                f"No schedule exists for {week_start}"
            )
    
        return jsonify(asdict(schedule))
    finally:
        conn.close()

# Save all assignments on a single shift
@scheduling_bp.route("/api/schedules/shifts/<int:shift_id>/assignments", methods=["POST"])
@login_required
@manager_required
def save_shift_assignments(shift_id):

    service, conn = _build_scheduling_service()

    try:

        payload = request.get_json()

        result = service.save_shift_assignments(shift_id, payload)

        return jsonify(result)
    finally:
        conn.close()


# Add an assignment to a draft
@scheduling_bp.route("/api/schedules/assignments", methods=["POST"])
@login_required
@manager_required
def add_assignment():

    service, conn = _build_scheduling_service()
    
    try:
        payload = request.get_json()

        assignment = service.create_shift_assignment(
            schedule_id=payload["schedule_id"],
            employee_id=payload["employee_id"],
            role_id=payload["role_id"],
            shift_id=payload["shift_id"],
            schedule_date=payload["schedule_date"],
            hours=payload["hours"]
        )
    
        return jsonify(asdict(assignment)), 201
        
    finally:
        conn.close()

# Change an assignment
@scheduling_bp.route("/api/schedules/assignments/<int:assignment_id>", methods=["PUT"])
@login_required
@manager_required
def update_assignment(assignment_id):

    service, conn = _build_scheduling_service()
    
    try:
        payload = request.get_json()

        assignment = service.update_shift_assignment(
            payload["week_start"],
            assignment_id,
            payload["role_id"],
            payload["employee_id"],
            payload["workday_id"]
        )

        if assignment is None:
            return api_error(
                404,
                "ASSIGNMENT_NOT_FOUND",
                f"Assignment {id} does not exist."
            )
    
        return jsonify(asdict(assignment))
        
    finally:
        conn.close()

# Remove an assignment
@scheduling_bp.route("/api/schedules/assignments/<int:assignment_id>", methods=["DELETE"])
@login_required
@manager_required
def remove_assignment(assignment_id):

    service, conn = _build_scheduling_service()

    try:

        service.remove_shift_assignment(assignment_id)

        return "", 204
    
    finally:
        conn.close()

# Labor cost compared to budget
@scheduling_bp.route("/api/schedules/cost", methods=["GET"])
@login_required
@manager_required
def compute_cost():

    service, conn = _build_scheduling_service()

    try:
        week = request.args.get("week_start")
        cost = service.compute_cost(week)

        return jsonify(cost)
    
    finally:
        conn.close()

# Approve a week
@scheduling_bp.route("/api/schedules/approve", methods=["POST"])
@login_required
@manager_required
def approve_week():

    service, conn = _build_scheduling_service()

    try:
        payload = request.get_json()
        week_start = payload["week_start"]

        accept_over_budget = payload.get(
            "accept_over_budget",
            False
        )

        summary = service.get_schedule_summary(service.get_week(week_start).schedule_id)  

        if (summary["variance"] < 0 and not accept_over_budget):
            return api_error(
                409,
                "BUDGET_WARNING",
                "Schedule exceeds labor budget."
            )

        result = service.approve_week(week_start)

        return jsonify(asdict(result))
    
    finally:
        conn.close()


@scheduling_bp.route("/shift_management")
@login_required
@manager_required
def shift_management():

    service, conn = _build_scheduling_service()

    try:

        data = service.get_shift_management_data()

        return render_template(
            "shift_management.html",
            shifts=data["shifts"],
            requirements=data["requirements"],
            workdays=data["workdays"],
            roles=data["roles"]
        )

    finally:
        conn.close()

@scheduling_bp.route("/shift_management/workdays", methods=["POST"])
@login_required
@manager_required
def update_workdays():
    
    service, conn = _build_scheduling_service()

    try:

        selected_ids = request.form.getlist("workday_ids")

        all_workdays = service.availability_service.get_workdays()

        for workday in all_workdays:

            active = (str(workday["workday_id"]) in selected_ids)

            service.availability_service.update_workday(workday["workday_id"], active)

        return redirect(
            url_for("scheduling.shift_management")
        )

    finally:
        if conn:
            conn.close()

@scheduling_bp.route("/shift_management/create_shift", methods=["POST"])
@login_required
@manager_required
def create_shift():
    
    service, conn = _build_scheduling_service()

    try:

        service.availability_service.create_shift(
            request.form["shift_name"],
            request.form["start_time"],
            request.form["end_time"]
        )

        return redirect(url_for("scheduling.shift_management"))

    finally:
        if conn:
            conn.close()
            
@scheduling_bp.route("/shift_management/delete_shift/<int:shift_id>", methods=["POST"])
@login_required
@manager_required
def delete_shift(shift_id):

    service, conn = _build_scheduling_service()

    try:

        service.availability_service.delete_shift(shift_id)

        return redirect(url_for("scheduling.shift_management"))

    finally:
        if conn:
            conn.close()

@scheduling_bp.route("/shift_management/update_shift/<int:shift_id>", methods=["POST"])
@login_required
@manager_required
def update_shift(shift_id):

    service, conn = _build_scheduling_service()

    try:

        service.availability_service.update_shift(
            shift_id,
            request.form["shift_name"],
            request.form["start_time"],
            request.form["end_time"]
        )

        return redirect(url_for("scheduling.shift_management"))

    finally:
        if conn:
            conn.close()

@scheduling_bp.route("/shift_management/create_staffing_requirement", methods=["POST"])
@login_required
@manager_required
def create_staffing_requirement():

    service, conn = _build_scheduling_service()

    try:

        selected_workdays = request.form.getlist("workday_ids")

        if not selected_workdays:
            raise ValidationError([
                {
                    "field": "workday_ids",
                    "issue": "At least one workday must be selected"
                }
            ])

        for workday_id in selected_workdays:

            service.create_staffing_requirement(
                workday_id,
                request.form["shift_id"],
                request.form["role_id"],
                request.form["required_count"]
            )

        return redirect(url_for("scheduling.shift_management"))

    finally:
        if conn:
            conn.close()

@scheduling_bp.route("/shift_management/delete_staffing_requirement", methods=["POST"])
@login_required
@manager_required
def delete_staffing_requirement():

    service, conn = _build_scheduling_service()

    try:

        service.delete_staffing_requirement(
            request.form["requirement_id"],
        )

        return redirect(url_for("scheduling.shift_management"))

    finally:
        if conn:
            conn.close()

@scheduling_bp.route("/shift_management/update_staffing_requirement", methods=["POST"])
@login_required
@manager_required
def update_staffing_requirement():

    service, conn = _build_scheduling_service()

    try:

        service.update_staffing_requirement(
            request.form["requirement_id"],
            request.form["required_count"]
        )

        return redirect(url_for("scheduling.shift_management"))

    finally:
        if conn:
            conn.close()

@scheduling_bp.route("/api/schedules/shifts/<int:shift_id>", methods=["GET"])
@login_required
def get_shift_details(shift_id):

    service, conn = _build_scheduling_service()

    try:

        schedule_id = request.args.get("schedule_id", type=int)

        schedule_date = date.fromisoformat(request.args.get("schedule_date"))

        workday_id = schedule_date.isoweekday()

        details = service.get_shift_details(schedule_id, shift_id, schedule_date, workday_id)

        return jsonify(details)

    finally:
        conn.close()