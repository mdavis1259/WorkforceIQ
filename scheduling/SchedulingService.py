"""
Main data flows:

Planning - Scheduling collects: 
            - availability and time off from Availability Management,
            - wages and hour limits from Employee Management,
            - and required labor hours and budget from Forecasting.
           It uses theses to create a draft schedule.

Approval - The manager reviews the draft and can edit it.
           Scheduling checks each edit against the rules and records the approval.

Review - Only Managers can make changes to the schedule.
         Employees can only view their own schedule.            

Every Shift Assignment must follow four rules:
     - The employee is available for the date and shift
     - The employee's role matches the required role
     - The employee's total hours for the week stay at or below max_hours_per_week
     - The employee does not have two overlapping shifts on the same day

The weekly labor budget is a limit honored by the application; however, going over is allowed
with a warning, since the Manager has the final say.
"""

from shared.exceptions import ValidationError, RuleViolationError, ForecastMissingError
from datetime import datetime, time, timedelta
from scheduling.ShiftAssignment import ShiftAssignment

class SchedulingService:

    def __init__(
        self, 
        scheduling_repository, 
        employee_service,
        forecasting_service,
        availability_service
    ):
        self.scheduling_repository = scheduling_repository
        self.employee_service = employee_service
        self.availability_service = availability_service
        self.forecasting_service = forecasting_service

    def ensure_schedule_is_editable(self, schedule_id):
        schedule = self.scheduling_repository.get_schedule_by_id(schedule_id)
        if schedule.status == "Approved":
            raise ValidationError("Approved schedules cannot be modified.")

        return schedule

    def get_shift_duration(self, shift_id):
        shift = self.availability_service.get_shift_by_id(shift_id)
        if shift is None:
            raise ValidationError(f"Shift {shift_id} not found.")

        try:
            start = datetime.combine(datetime.min.date(), time.fromisoformat(shift.start_time))
            end = datetime.combine(datetime.min.date(), time.fromisoformat(shift.end_time))
        except (TypeError, ValueError) as error:
            raise ValidationError(f"Shift {shift_id} has invalid start or end times.") from error

        if end <= start:
            raise ValidationError(f"Shift {shift_id} must end after it starts on the same day.")

        return (end - start).total_seconds() / 3600

    def validate_shift_assignment(self, assignment: ShiftAssignment, week_start):
        employee = self.employee_service.get_employee(assignment.employee_id)

        # Required Role
        print("EMPLOYEE ROLE:", employee.role_id, type(employee.role_id))
        print("ASSIGNMENT:", assignment.role_id, type(assignment.role_id))
        print("EQUAL:", employee.role_id == assignment.role_id)


        if employee.role_id != int(assignment.role_id):
            raise RuleViolationError(
                f"Employee role {employee.role_id} does not match required role {assignment.role_id}.",
                [
                    {
                        "rule": "ROLE",
                        "employee_id": assignment.employee_id,
                        "issue": (
                            f"Employee role {employee.role_id} "
                            f"does not match required role "
                            f"{assignment.role_id}."
                        )
                    }
                ]
            )

        # Availability
        if not self.availability_service.is_available(
            assignment.employee_id,
            assignment.schedule_date,
            assignment.shift_id
        ):
            raise RuleViolationError(
                f"Employee {assignment.employee_id} is not available for {assignment.schedule_date} shift {assignment.shift_id}",
                [
                    {
                        "rule": "AVAILABILITY",
                        "employee_id": assignment.employee_id,
                        "issue": (
                            f"Employee {assignment.employee_id} "
                            f"is not available for "
                            f"{assignment.schedule_date} shift "
                            f"{assignment.shift_id}."
                        )
                    }
                ]
            )

        self._validate_weekly_hour_limit(
            employee,
            assignment.hours,
            week_start,
        )
        
        # Overlap
        if self.scheduling_repository.has_overlapping_assignment(
            assignment.employee_id,
            assignment.schedule_date,
            assignment.shift_id
        ):
            raise RuleViolationError(
                f"Employee already has an assignment that overlaps with shift {assignment.shift_id} on {assignment.schedule_date}",
                [
                    {
                        "rule": "OVERLAP",
                        "employee_id": assignment.employee_id,
                        "issue": (
                            f"Employee alread has an assignment "
                            f"that overlaps with shift "
                            f"{assignment.shift_id} on "
                            f"{assignment.schedule_date}."

                        )
                    }
                ]
            )

        return True

    def _validate_weekly_hour_limit(self, employee, hours, week_start):
        current_hours = self.scheduling_repository.get_employee_hours_for_week(
            employee.employee_id,
            week_start,
        )

        if current_hours + hours > employee.max_hours_per_week:
            raise RuleViolationError(
                "Assignment breaks one or more scheduling rules.",
                [
                    {
                        "rule": "WEEKLY_HOUR_LIMIT",
                        "employee_id": employee.employee_id,
                        "employee_name": (
                            f"{employee.first_name} {employee.last_name}"
                        ),
                        "issue": (
                            f"Would total {current_hours + hours} "
                            f"hours; limit is {employee.max_hours_per_week}"
                        ),
                    }
                ],
            )

    def save_shift_assignments(self, shift_id, payload):
        try:
            result = self._save_shift_assignments(shift_id, payload)
            self.scheduling_repository.commit()
            return result
        except Exception:
            self.scheduling_repository.rollback()
            raise

    def _save_shift_assignments(self, shift_id, payload):
        self.ensure_schedule_is_editable(payload["schedule_id"])
        shift_hours = self.get_shift_duration(shift_id)

        self.scheduling_repository.delete_shift_assignments(
            payload["schedule_id"],
            shift_id,
            payload["schedule_date"],
            commit=False,
        )

        created_assignments = []

        for assignment in payload["assignments"]:
            if not assignment["employee_id"]:
                continue

            candidate_assignment = ShiftAssignment(
                    schedule_id=payload["schedule_id"],
                    employee_id=assignment["employee_id"],
                    role_id=assignment["role_id"],
                    shift_id=shift_id,
                    schedule_date=payload["schedule_date"],
                    hours=shift_hours
            )

            schedule = self.scheduling_repository.get_schedule_by_id(payload["schedule_id"])
            week_start = schedule.week_start
            workday_id = datetime.fromisoformat(payload["schedule_date"]).date().isoweekday()
            
            self.validate_shift_assignment(candidate_assignment, week_start)

            created_assignments.append(self.create_shift_assignment(
                    schedule_id=payload["schedule_id"],
                    employee_id=assignment["employee_id"],
                    role_id=assignment["role_id"],
                    shift_id=shift_id,
                    schedule_date=payload["schedule_date"],
                    hours=shift_hours,
                    commit=False,
            ))

        return created_assignments

    def delete_shift_assignments(self, schedule_id, shift_id, schedule_date):
        self.scheduling_repository.delete_shift_assignments(schedule_id, shift_id, schedule_date)

    def create_shift_assignment(
        self, 
        schedule_id, 
        employee_id, 
        role_id, 
        shift_id, 
        schedule_date, 
        hours,
        commit=True,
    ):
    
        if schedule_id is None:
            raise ValidationError("Schedule ID is required.")

        schedule = self.ensure_schedule_is_editable(schedule_id)

        employee = self.employee_service.get_employee(employee_id)
        self._validate_weekly_hour_limit(employee, hours, schedule.week_start)

        employee_name = f"{employee.first_name} {employee.last_name}"

        role_name = self.employee_service.get_role_name_by_role_id(role_id)

        return self.scheduling_repository.create_shift_assignment(
            schedule_id,
            employee_id,
            employee_name,
            role_id,
            role_name,
            shift_id,
            schedule_date,
            hours,
            commit=commit,
        )

    def update_shift_assignment(self, week_start, assignment_id, role_id, employee_id, workday_id):
        assignment = self.scheduling_repository.get_shift_assignment(assignment_id)
        self.ensure_schedule_is_editable(assignment.schedule_id)
        assignment.employee_id = employee_id
        assignment.role_id = role_id

        self.validate_shift_assignment(assignment, week_start)
    
        return self.scheduling_repository.update_shift_assignment(
            assignment_id, role_id, employee_id
        )

    def remove_shift_assignment(self, assignment_id):
        assignment = self.scheduling_repository.get_shift_assignment(assignment_id)
        self.ensure_schedule_is_editable(assignment.schedule_id)
        self.scheduling_repository.delete_shift_assignment(assignment_id)

    def get_shift_details(self, schedule_id, shift_id, schedule_date, workday_id):

        schedule = self.scheduling_repository.get_schedule_by_id(schedule_id)

        available_employees = self.availability_service.list_available(schedule_date, shift_id)

        assignments = self.scheduling_repository.get_assignments_for_shift(schedule_id, schedule_date, shift_id)

        requirements = self.scheduling_repository.get_staffing_requirements_by_shift(workday_id, shift_id)

        required_count = sum(r.required_count for r in requirements)

        assigned_count = len(assignments)

        shift_name = self.availability_service.get_shift_name_by_id(shift_id)

        return {
            "schedule_id": schedule_id,
            "schedule_status": schedule.status,
            "shift_id": shift_id,
            "shift_name": shift_name,
            "schedule_date": schedule_date.isoformat(),
            "required_count": required_count,
            "assigned_count": assigned_count,
            "open_slots": required_count - assigned_count,
            "requirements": [
                {
                    "role_id": r.role_id,
                    "role_name": r.role_name,
                    "required_count": r.required_count
                }
                for r in requirements
            ],
            "available_employees": [
                {
                    "employee_id": e["employee_id"],
                    "role_id": e["role"],
                    "employee_name": e["name"]
                }
                for e in available_employees
            ],
            "assignments": [
                {
                    "assignment_id": a.assignment_id,
                    "employee_id": a.employee_id,
                    "role_id": a.role_id,
                    "employee_name": a.employee_name,
                    "role_name": a.role_name
                }
                for a in assignments
            ]
        }

    def get_schedule(self, schedule_id):
        return self.scheduling_repository.get_schedule_by_id(schedule_id)
    
    def get_schedule_events(self, schedule_id):

        assignments = self.scheduling_repository.get_shift_assignments(schedule_id)

        grouped = {}

        for assignment in assignments:

            key = (assignment.schedule_date, assignment.shift_id)

            grouped.setdefault(key, []).append(assignment)

        events = []

        for (schedule_date, shift_id), shift_assignments in grouped.items():

            shift = self.availability_service.get_shift_by_id(shift_id)

            assigned_count = len(shift_assignments)

            events.append({
                "id": shift_id,
                "title": (
                    f"{shift.shift_name}: "
                    f"({assigned_count})"
                ),
                "start": (
                    f"{schedule_date}"
                    f"T{shift.start_time}"
                ),
                "end": (
                    f"{schedule_date}"
                    f"T{shift.end_time}"
                ),
                "extendedProps": {
                    "scheduleId": schedule_id,
                    "shiftId": shift_id,
                    "scheduleDate": schedule_date
                }
            })

        return events

    # ==========================================
    # STAFFING REQUIREMENTS
    # ==========================================

    def list_staffing_requirements(self):

        return self.scheduling_repository.get_staffing_requirements()

    def create_staffing_requirement(
        self,
        workday_id,
        shift_id,
        role_id,
        required_count
    ):

        if workday_id is None:
            raise ValidationError(
                "Workday is required."
            )

        if shift_id is None:
            raise ValidationError(
                "Shift is required."
            )

        if role_id is None:
            raise ValidationError(
                "Role is required."
            )

        if required_count is None:
            raise ValidationError(
                "Required count is required."
            )

        if int(required_count) < 1:
            raise ValidationError(
                "Required count must be greater than zero."
            )

        if self.scheduling_repository.staffing_requirement_exists(workday_id, shift_id, role_id):
            return None

        return self.scheduling_repository.create_staffing_requirement(
            workday_id,
            shift_id,
            role_id,
            required_count
        )

    def update_staffing_requirement(
        self,
        requirement_id,
        required_count
    ):

        if requirement_id is None:
            raise ValidationError(
                "Requirement ID is required."
            )

        if required_count is None:
            raise ValidationError(
                "Required count is required."
            )

        if int(required_count) < 1:
            raise ValidationError(
                "Required count must be greater than zero."
            )

        return self.scheduling_repository.update_staffing_requirement(
            requirement_id,
            required_count
        )

    def delete_staffing_requirement(
        self,
        requirement_id
    ):

        if requirement_id is None:
            raise ValidationError(
                "Requirement ID is required."
            )

        self.scheduling_repository.delete_staffing_requirement(requirement_id)

    # ===================================================
    # SCHEDULE GENERATION
    # ===================================================

    def create_schedule(self, week_start, commit=True):
        
        if not week_start:
            raise ValidationError("Week start date is required.")

        existing = self.get_week(week_start)
        if existing:
            return existing

        return self.scheduling_repository.create_schedule(week_start, commit=commit)

    def get_schedule_date(self, week_start, workday_id):
        start = datetime.fromisoformat(week_start).date()
        schedule_date = start + timedelta(days=workday_id - 1)
        return schedule_date.isoformat()

    def get_week(self, week_start):

        return self.scheduling_repository.get_schedule_by_week(week_start)

    def validate_forecast_exists(self, week_start):

        if self.forecasting_service is None:
            return

        week_start_date = datetime.fromisoformat(week_start).date()
        week_end = (week_start_date + timedelta(days=6)).isoformat()

        summary = self.forecasting_service.get_forecast_summary(week_start, week_end)

        if summary["status"] != "approved":
            raise ForecastMissingError()

    def generate_week(self, week_start):
        try:
            result = self._generate_week(week_start)
            self.scheduling_repository.commit()
            return result
        except Exception:
            self.scheduling_repository.rollback()
            raise

    def _generate_week(self, week_start):
        self.validate_forecast_exists(week_start)

        schedule = self.create_schedule(week_start, commit=False)

        summary = {
            "requirements_processed": 0,
            "employees_considered": 0,
            "employees_assigned": 0,
            "unfilled_requirements": 0,
            "requirements": [],
            "daily_labor_cost": {},
            "daily_labor_budget": {},
            "daily_variance": {}
        }

        requirements = self.scheduling_repository.get_staffing_requirements()

        considered_employee_ids = set()

        for requirement in requirements:

            summary["requirements_processed"] += 1

            required_count = requirement.required_count
            shift_hours = self.get_shift_duration(requirement.shift_id)

            schedule_date = self.get_schedule_date(
                week_start, requirement.workday_id
            )

            employees = self.employee_service.get_employees_by_role(requirement.role_id)

            for employee in employees:
                considered_employee_ids.add(employee.employee_id)

            summary["employees_considered"] = len(considered_employee_ids)

            assigned_count = 0

            if not employees:
                summary["unfilled_requirements"] += 1

                summary["requirements"].append({
                    "workday_id": requirement.workday_id,
                    "shift_id": requirement.shift_id,
                    "role_id": requirement.role_id,
                    "required_count": requirement.required_count,
                    "assigned_count": 0
                })

                continue

            # Candidate filtering for performance.
            # validate_shift_assignment() remains the authoritative rule check.

            candidate_employees = employees

            # Employee Availability Filter
            available_employees = []

            for employee in candidate_employees:
                if self.availability_service.is_available(
                    employee.employee_id,
                    schedule_date,
                    requirement.shift_id
                ):
                    available_employees.append(employee)
            candidate_employees = available_employees

            # Weekly hour limit filter
            candidate_employees = [
                employee
                for employee in candidate_employees
                if (self.scheduling_repository.get_employee_hours_for_week(
                    employee.employee_id, week_start) + shift_hours <= employee.max_hours_per_week)]

            # Overlap filter
            candidate_employees = [
                employee
                for employee in candidate_employees
                if not self.scheduling_repository.has_overlapping_assignment(
                    employee.employee_id,
                    schedule_date,
                    requirement.shift_id
                )
            ]

            if not candidate_employees:
                
                summary["unfilled_requirements"] += 1

                summary["requirements"].append({
                    "schedule_date": requirement.workday_id,
                    "shift_id": requirement.shift_id,
                    "role_id": requirement.role_id,
                    "required_count": required_count,
                    "assigned_count": assigned_count
                })

                continue

            for i in range(required_count):

                if not candidate_employees:
                    break

                employee = candidate_employees.pop(0)

                assignment = ShiftAssignment(
                    schedule_id=schedule.schedule_id,
                    employee_id=employee.employee_id,
                    role_id=requirement.role_id,
                    shift_id=requirement.shift_id,
                    schedule_date=schedule_date,
                    hours=shift_hours
                )

                self.validate_shift_assignment(assignment, week_start)

                self.create_shift_assignment(
                    assignment.schedule_id,
                    assignment.employee_id,
                    assignment.role_id,
                    assignment.shift_id,
                    assignment.schedule_date,
                    assignment.hours,
                    commit=False,
                )

                labor_cost = employee.hourly_rate * shift_hours

                if schedule_date not in summary["daily_labor_cost"]:
                    summary["daily_labor_cost"][schedule_date] = 0

                summary["daily_labor_cost"][schedule_date] += labor_cost

                assigned_count += 1
                summary["employees_assigned"] += 1

            if assigned_count < required_count:
                summary["unfilled_requirements"] += 1

            summary["requirements"].append({
                "schedule_date": requirement.workday_id,
                "shift_id": requirement.shift_id,
                "role_id": requirement.role_id,
                "required_count": required_count,
                "assigned_count": assigned_count
            })

            forecasts = []

            if self.forecasting_service:
                forecasts = self.forecasting_service.get_forecasts()

            for forecast in forecasts:

                forecast_date = forecast.forecast_date

                if forecast_date in summary["daily_labor_cost"]:

                    budget = forecast.labor_budget

                    actual = summary["daily_labor_cost"][forecast_date]

                    summary["daily_labor_budget"][forecast_date] = budget

                    summary["daily_variance"][forecast_date] = round(budget - actual, 2)

        return schedule, summary

    def get_schedule_summary(self, schedule_id):

        schedule = self.scheduling_repository.get_schedule_by_id(schedule_id)
        status = schedule.status
        week_start = schedule.week_start
        week_end = (datetime.fromisoformat(schedule.week_start).date() + timedelta(days=6)).isoformat()
        forecast_summary = self.forecasting_service.get_forecast_summary(week_start, week_end)

        assignments = self.scheduling_repository.get_shift_assignments(schedule_id)

        unfilled_slots = self.get_open_slots_for_week(week_start, assignments)

        labor_budget = forecast_summary["labor_budget"]
        projected_labor_cost = 0

        for assignment in assignments:

            employee = self.employee_service.get_employee(assignment.employee_id)
            projected_labor_cost += (employee.hourly_rate * assignment.hours)      

        variance = round(labor_budget - projected_labor_cost, 2)
        within_budget = variance >= 0
        

        return {
            "status": status,
            "unfilled_slots": unfilled_slots,
            "projected_labor_cost": round(projected_labor_cost, 2),
            "labor_budget": labor_budget,
            "variance": variance,
            "within_budget": within_budget
        }

    def approve_week(self, week_start):

        self.validate_forecast_exists(week_start)

        schedule = self.get_week(week_start)

        if schedule is None:
            raise ValidationError("Schedule not found.")

        self.scheduling_repository.update_schedule_status(schedule.schedule_id, "Approved")

        return self.get_week(week_start)
    
    # ===================================================
    # ASSIGNMENTS
    # ===================================================
    def get_shift_assignments(
        self,
        schedule_id
    ):
        return self.scheduling_repository.get_shift_assignments(schedule_id)

    def get_open_slots_for_week(self, week_start, assignments):
        required_by_shift = {}
        for requirement in self.scheduling_repository.get_staffing_requirements():
            key = (
                self.get_schedule_date(week_start, requirement.workday_id),
                requirement.shift_id,
            )
            required_by_shift[key] = required_by_shift.get(key, 0) + requirement.required_count

        assigned_by_shift = {}
        for assignment in assignments:
            key = (assignment.schedule_date, assignment.shift_id)
            assigned_by_shift[key] = assigned_by_shift.get(key, 0) + 1

        return sum(
            max(0, required - assigned_by_shift.get(key, 0))
            for key, required in required_by_shift.items()
        )

    def get_projected_labor_cost(self, assignments):

        total_cost = 0
        for assignment in assignments:
            cost_per_hour = self.employee_service.get_hourly_rate(assignment.employee_id)
            total_cost += cost_per_hour * assignment.hours

        return total_cost

    def get_shift_management_data(self):

        requirements = self.scheduling_repository.get_staffing_requirements()

        display_requirements = []

        for requirement in requirements:

            shift = self.availability_service.get_shift_by_id(requirement.shift_id)
            workday_name = self.availability_service.get_workday_by_id(requirement.workday_id)

            display_requirements.append({
                "requirement_id": requirement.requirement_id,
                "shift_name": shift.shift_name,
                "workday_name": workday_name,
                "role_name": requirement.role_name,
                "required_count": requirement.required_count
            })

        return {
            "workdays": self.availability_service.get_workdays(),
            "shifts": self.availability_service.get_shifts(),
            "roles": self.employee_service.list_roles(),
            "requirements": display_requirements
            
        }

    def is_over_budget(self, week_start):

        schedule = self.get_week(week_start)

        if schedule is None:
            raise ValidationError("Schedule not found.")

        summary = self.get_schedule_summary(schedule.schedule_id)

        return (
            summary["projected_labor_cost"]
            > summary["labor_budget"]
        )

    def compute_cost(self, week_start):

        schedule = self.get_week(week_start)

        if schedule is None:
            raise ValidationError("Schedule not found.")

        summary = self.get_schedule_summary(schedule.schedule_id)

        return {
            "projected_labor_cost": summary["projected_labor_cost"],
            "labor_budget": summary["labor_budget"],
            "variance": summary["variance"],
            "within_budget": summary["within_budget"]
        }