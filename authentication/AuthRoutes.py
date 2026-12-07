"""Routes for the Authentication module.

Routes handle HTTP requests and responses. Authentication business rules live
in AuthService.py, while user account data is managed by UserService.py.

Pages (HTML)
    GET       /                         everyone
    GET/POST  /login                    everyone
    POST      /register                 everyone
    POST      /logout                   employees
    POST      /add_employee             managers

API (JSON)
    GET       /api/auth/me              employee
    GET       /api/users                administrators
    POST      /api/users                administrators
    POST      /api/users/temporary      administrators
    PATCH     /api/users/<user_id>      administrators

Every mutating request requires the session CSRF token: send an
X-CSRF-Token header for API requests or a csrf_token form field for HTML forms.
All errors are custom from shared.exceptions, as specified in the SDS section 8.8
Login and registration are available anonymously.
"""
from contextlib import contextmanager
from functools import wraps
import hmac
import secrets
import uuid

from flask import (
    Blueprint,
    current_app,
    jsonify,
    render_template,
    request,
    redirect,
    url_for,
    session,
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user,   
)

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri="memory://"
)

from decimal import Decimal, InvalidOperation

from authentication.AuthRepository import AuthRepository
from database.connection import get_db_connection
from user_management.User import User
from user_management.UserService import UserService
from user_management.UserRepository import UserRepository
from employee_management.EmployeeService import EmployeeService
from employee_management.EmployeeRepository import EmployeeRepository
from authentication.AuthService import AuthService
from werkzeug.security import generate_password_hash

from shared.exceptions import (
    InvalidCredentialsError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError
)


auth_bp = Blueprint (
    "auth",
    __name__,
    template_folder="templates"
)

LEVEL_NAMES = {"Associate": 1, "Manager": 2, "Administrator": 3, "Admin": 3}

# -----Helper functions --------------------------------
@contextmanager
def auth_service():
    """Opens the database, hands back an EmployeeService, always closes it."""
    connection = get_db_connection()
    try:
        employee_service = EmployeeService(EmployeeRepository(connection))
        user_service = UserService(UserRepository(connection), employee_service)
        yield AuthService(AuthRepository(connection), user_service, employee_service)
    finally:
        connection.close()

def is_api_request():
    return request.path.startswith("/api/")

def forbidden(message="You do not have permission to do that."):
    if is_api_request():
        return api_error(403, "FORBIDDEN", message)
    return message, 403

def check_registration_fields(fields):
    errors = []
    if not fields["username"]:
        errors.append("Username is required.")
    if not fields["password"]:
        errors.append("Password is required.")
    if not fields["first_name"]:
        errors.append("First name is required.")
    elif any(character.isdigit() for character in fields["first_name"]):
        errors.append("First name must not contain numbers.")
    if not fields["last_name"]:
        errors.append("Last name is required.")
    elif any(character.isdigit() for character in fields["last_name"]):
        errors.append("Last name must not contain numbers.")
    if not fields["job_title"]:
        errors.append("Job title is required.")

    level = LEVEL_NAMES.get(fields["level"])
    if level is None or level not in (1, 2, 3):
        errors.append("Please select a valid level.")

    hourly_rate = None
    if fields["hourly_rate"]:
        try:
            hourly_rate = _parse_hourly_rate(fields["hourly_rate"])
        except ValidationError as error:
            errors.extend(detail["issue"] for detail in error.details)
    else:
        errors.append("Hourly wage is required.")
    return errors

def manager_required(view):
    """Only Managers (level 2) and Administrators (level 3) may continue."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if (not current_user.is_authenticated
                or current_user.system_role_id not in (2, 3)):
            return forbidden()
        return view(*args, **kwargs)
    return wrapper

def admin_required(view):
    """Only Administrators (level 3) may continue."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if (not current_user.is_authenticated
                or current_user.system_role_id != 3):
            return forbidden()
        return view(*args, **kwargs)
    return wrapper

# ----- CSRF -------------------------------------------------------------
def csrf_token():
    """The signed-in session's CSRF token (created the first time it is needed)."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def csrf_is_valid():
    expected = session.get("csrf_token", "")
    sent = (request.headers.get("X-CSRF-Token")
            or request.form.get("csrf_token", ""))
    return bool(expected) and hmac.compare_digest(sent.encode(),
                                                  expected.encode())


@auth_bp.app_context_processor
def add_csrf_token_to_templates():
    """Lets any template write {{ csrf_token() }}."""
    return {"csrf_token": csrf_token}


@auth_bp.before_request
def check_auth_csrf():
    """Require authentication and a session token before changing auth data."""
    public_endpoints = {"auth.login", "auth.register", "auth.get_current_user"}
    if request.endpoint not in public_endpoints and not current_user.is_authenticated:
        if is_api_request():
            return api_error(401, "UNAUTHENTICATED", "Please sign in.")
        return current_app.login_manager.unauthorized()

    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not csrf_is_valid():
        if is_api_request():
            return api_error(403, "CSRF_FAILED",
                             "Missing or invalid CSRF token.")
        return ("Missing or invalid security token. "
                "Reload the page and try again."), 403

# ----- API Error Handling ------------------------------------------------

def api_error(status, code, message, details=None):
    """The single error format from SDS section 8.8."""
    error = {"code": code, "message": message,
             "request_id": uuid.uuid4().hex[:8]}
    if details is not None:
        error["details"] = details
    return jsonify({"error": error}), status


def _parse_hourly_rate(value):
    try:
        hourly_rate = Decimal(value)
    except (InvalidOperation, ValueError) as error:
        raise ValidationError([{
            "field": "hourly_rate",
            "issue": "Hourly wage must be a valid number."
        }]) from error

    if not hourly_rate.is_finite() or hourly_rate < 0:
        raise ValidationError([{
            "field": "hourly_rate",
            "issue": "Hourly wage must be a valid number."
        }])
    if hourly_rate.as_tuple().exponent < -2:
        raise ValidationError([{
            "field": "hourly_rate",
            "issue": "Hourly wage must have no more than 2 digits after the decimal point."
        }])
    return hourly_rate

@auth_bp.errorhandler(ValidationError)
def handle_validation_error(error):
    if is_api_request():
        return api_error(400, "VALIDATION_ERROR",
                         "One or more fields are invalid.", error.details)
    return str(error), 400

# ----- HTML Routes ------------------------------------------------------------

@auth_bp.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("auth.login"))

@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    error = None
    error_code = 200

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        try:
            with auth_service() as service:
                user = service.authenticate(
                    username,
                    password
                )

        except InvalidCredentialsError as e:
            error = str(e)
            error_code = 401
        except PermissionDeniedError as problem:
            error = str(problem)
            error_code = 403

        else:
            login_user(user)
            session["csrf_token"] = secrets.token_hex(16)

            if user.system_role_id == 0:
                return redirect(url_for("auth.level_select"))

            # Else, go to dashboard
            return redirect(url_for("dashboard"))
        
        
    return render_template("login.html", error=error), error_code if error else 200

# Registration for new users.
@auth_bp.route("/register", methods=["POST"])
def register():
    # Get form data and validate
    fields = {
        "username": request.form.get("username", "").strip(),
        "password": request.form.get("password", ""),
        "first_name": request.form.get("first_name", "").strip(),
        "last_name": request.form.get("last_name", "").strip(),
        "job_title": request.form.get("job_title", "").strip(),
        "level": request.form.get("level", "").strip(),
        "hourly_rate": request.form.get("hourly_rate", "").strip(),
    }

    errors = check_registration_fields(fields)

    # If errors, return to registration page with errors and pre-filled fields 
    if errors:
        return render_template(
            "login.html",
            registration_error=" ".join(errors),
            registration_open=True,
            registration=fields,
        ), 400

    with auth_service() as service:
        try:
            system_role_id = LEVEL_NAMES[fields["level"]]
            if service.user_service.get_user_by_username(fields["username"]):
                raise ValidationError([{
                    "field": "username",
                    "issue": "Username already exists.",
                }])

            # Save an existing role, or create one for this new job title.
            role = service.employee_service.get_role_by_name(fields["job_title"].strip())
            if role is None:
                role_id = service.employee_service.create_role(
                    role_name=fields["job_title"].strip(),
                    system_role_id=system_role_id,
                    commit=False,
                )
            else:
                role_id = role["role_id"]

            data = {
                "first_name": fields["first_name"],
                "last_name": fields["last_name"],
                "role_id": role_id,
                "hourly_rate": float(fields["hourly_rate"]),
            }

            employee_id = service.employee_service.create_employee(
                data,
                commit=False,
            ).employee_id

            user = service.register(
                username=fields["username"],
                password_hash=generate_password_hash(
                    fields["password"]
                ),
                system_role_id=system_role_id,
                employee_id=employee_id,
            )
            service.auth_repo.commit()
            userid = user.userid
        except Exception as error:
            service.auth_repo.rollback()
            return render_template(
                "login.html",
                registration_error=str(error),
                registration_open=True,
                registration=fields,
            ), 400

    session["userid"] = userid
    session["username"] = fields["username"]
    session["system_role_id"] = system_role_id
    session["csrf_token"] = secrets.token_hex(16)

    login_user(user)

    return redirect(url_for("dashboard"))

@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("auth.login"))

@auth_bp.route("/add_employee", methods=["POST"])
@manager_required
def add_employee():
    with auth_service() as service:
        try:
            fields = request.form
            role = service.employee_service.get_role_by_name(fields["role_name"])
            if role is None:
                raise NotFoundError(f"Role {fields['role_name']} was not found.")
            role_id = role.role_id

            data = {
                "first_name": fields["first_name"],
                "last_name": fields["last_name"],
                "role_id": role_id,
                "hourly_rate": fields["hourly_rate"],
            }

            employee_id = service.employee_service.create_employee(data).employee_id
            service.auth_repo.commit()
            return jsonify({"employee_id": employee_id}), 201
        except ValidationError as error:
            service.auth_repo.rollback()
            return api_error(
                400,
                "VALIDATION_ERROR",
                "One or more fields are invalid.",
                error.details,
            )
        except NotFoundError as error:
            service.auth_repo.rollback()
            return api_error(404, "NOT_FOUND", str(error))

# -- API Routes ------------------------------------------------------------

@auth_bp.route("/api/auth/me", methods=["GET"])
def get_current_user():
    try:
        if not current_user.is_authenticated:
            raise InvalidCredentialsError("Please sign in.")
        user_id = getattr(current_user, "userid", None)
        username = getattr(current_user, "username", None)
        system_role_id = getattr(current_user, "system_role_id", None)
        if not user_id or not username or system_role_id is None:
            raise InvalidCredentialsError("User authentication missing fields")
    except InvalidCredentialsError as error:
        return api_error(401, "INVALID_CREDENTIALS", str(error))
    return jsonify({
        "userid": user_id,
        "username": username,
        "system_role_id": system_role_id
    })

@auth_bp.route("/api/users", methods=["GET"])
@admin_required
def get_users():
    with auth_service() as service:
        users = service.user_service.list_users()
        return jsonify([{
            "userid": user.userid,
            "username": user.username,
            "system_role_id": user.system_role_id
        } for user in users])


@auth_bp.route("/api/users", methods=["POST"])
@admin_required
def create_user():
    with auth_service() as service:
        try:
            fields = request.form
            username = fields.get("username", "").strip()
            password = fields.get("password", "")
            raw_role_id = fields.get("system_role_id", "")
            raw_employee_id = fields.get("employee_id", "")
            details = []
            if not username:
                details.append({
                    "field": "username",
                    "issue": "Username is required.",
                })
            if not password:
                details.append({
                    "field": "password",
                    "issue": "Password is required.",
                })
            try:
                system_role_id = int(raw_role_id)
            except ValueError:
                details.append({
                    "field": "system_role_id",
                    "issue": "Invalid system role.",
                })
            try:
                employee_id = int(raw_employee_id)
            except ValueError:
                details.append({
                    "field": "employee_id",
                    "issue": "Employee association is required.",
                })
            if details:
                raise ValidationError(details)

            user, _ = service.user_service.create_user(
                username=username,
                system_role_id=system_role_id,
                employee_id=employee_id,
                password_hash=generate_password_hash(password),
                force_password_reset=True,
            )
            user_id = user.userid
            service.auth_repo.commit()
            return jsonify({"userid": user_id}), 201
        except ValidationError as error:
            service.auth_repo.rollback()
            return api_error(
                400,
                "VALIDATION_ERROR",
                "One or more fields are invalid.",
                error.details,
            )
        except NotFoundError as error:
            service.auth_repo.rollback()
            return api_error(404, "NOT_FOUND", str(error))


@auth_bp.route("/api/users/temporary", methods=["POST"])
@admin_required
def create_user_with_temporary_password():
    data = request.get_json()
    if not isinstance(data, dict):
        return api_error(400, "VALIDATION_ERROR", "A JSON object is required.")

    username = data.get("username")
    employee_id = data.get("employee_id")
    system_role_id = data.get("system_role_id")
    details = []
    if not isinstance(username, str) or not username.strip():
        details.append({"field": "username", "issue": "Username is required."})
    if type(employee_id) is not int or employee_id < 1:
        details.append({"field": "employee_id", "issue": "A valid employee ID is required."})
    if type(system_role_id) is not int or system_role_id not in (1, 2, 3):
        details.append({"field": "system_role_id", "issue": "Invalid system role."})
    if details:
        return api_error(400, "VALIDATION_ERROR", "One or more fields are invalid.", details)

    with auth_service() as service:
        try:
            service.employee_service.get_employee(employee_id)
            user, temporary_password = service.user_service.create_user(
                username=username.strip(),
                system_role_id=system_role_id,
                employee_id=employee_id,
                commit=False,
            )
            service.auth_repo.commit()
        except ValidationError as error:
            service.auth_repo.rollback()
            return api_error(400, "VALIDATION_ERROR", "One or more fields are invalid.", error.details)
        except NotFoundError as error:
            service.auth_repo.rollback()
            return api_error(404, "NOT_FOUND", str(error))

    response = jsonify({
        "user": {
            "userid": user.userid,
            "username": user.username,
            "employee_id": user.employee_id,
            "system_role_id": user.system_role_id,
        },
        "temporary_password": temporary_password,
    })
    response.headers["Cache-Control"] = "no-store"
    return response, 201


@auth_bp.route("/api/users/<int:user_id>", methods=["PATCH"])
@admin_required
def update_user(user_id):
    with auth_service() as service:
        try:
            fields = request.form
            user = service.user_service.get_user(user_id)
            if not user:
                raise NotFoundError(f"User with id {user_id} not found.")

            # Update user with new fields
            new_role = fields.get("system_role_id")
            new_active = fields.get("active")
            new_password = fields.get("password")

            if not (new_role or new_active or new_password):
                raise ValidationError("No valid fields provided for update.")

            if new_role:
                try:
                    new_role = int(new_role)
                except ValueError as error:
                    raise ValidationError([{
                        "field": "system_role_id",
                        "issue": "Invalid system role.",
                    }]) from error

            if new_active is not None:
                active_values = {
                    "1": True, "true": True, "yes": True, "on": True,
                    "0": False, "false": False, "no": False, "off": False,
                }
                normalized_active = new_active.strip().lower()
                if normalized_active not in active_values:
                    raise ValidationError([{
                        "field": "active",
                        "issue": "Active must be true or false.",
                    }])
                new_active = active_values[normalized_active]

            updated_user = User(
                userid=user_id,
                username=user.username,
                system_role_id=(
                    new_role
                    if new_role is not None and new_role != ""
                    else user.system_role_id
                ),
                force_password_reset=user.force_password_reset,
                password=generate_password_hash(new_password) if new_password else user.password,
                employee_id=user.employee_id,
                active=new_active if new_active is not None else user.active,
            )
            service.user_service.update_user(updated_user)
            service.auth_repo.commit()
            return jsonify({"message": "User updated successfully."}), 200
        except ValidationError as error:
            service.auth_repo.rollback()
            return api_error(
                400,
                "VALIDATION_ERROR",
                "One or more fields are invalid.",
                error.details,
            )
        except NotFoundError as error:
            service.auth_repo.rollback()
            return api_error(404, "NOT_FOUND", str(error))