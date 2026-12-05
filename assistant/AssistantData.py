"""AssistantData: read-only data access for the assistant (SDS 4.2, 8.6).

The assistant never writes and never runs its own SQL. It reads employees,
roles and qualifications through EmployeeService and availability through the
availability module. Loaders and the availability check are injectable for tests.
"""
from dataclasses import asdict


from dataclasses import asdict


from dataclasses import asdict


class AssistantData:
    def __init__(self, load_employees, load_roles, load_qualifications,
                 load_availability, check_availability, load_shifts=None):
        self._employees = load_employees
        self._roles = load_roles
        self._qualifications = load_qualifications
        self._availability = load_availability
        self._check_availability = check_availability
        self._shifts = load_shifts

    def employees(self):
        return [e for e in self._employees() if e.active]

    def role_names(self):
        return {r["role_id"]: r["role_name"] for r in self._roles()}

    def qualification_names(self):
        return {q["qualification_id"]: q["qualification_name"]
                for q in self._qualifications()}

    def shift_names(self):
        """{shift_id: shift_name}. Read from the Shifts table when a shift
        loader is given, so a shift is known even before anyone has saved
        availability for it; otherwise from availability rows."""
        if self._shifts is not None:
            return {row["shift_id"]: row["shift_name"]
                    for row in self._shifts()}
        return {row["shift_id"]: row["shift_name"]
                for row in self._availability()}

    def available_employee_ids(self, employee_ids, date, shift_id):
        return self._check_availability(employee_ids, date, shift_id)


def build_default_data():
    """Wire AssistantData to the real services. Needs a Flask app context."""
    from database.connection import get_db_connection
    from employee_management.EmployeeRepository import EmployeeRepository
    from employee_management.EmployeeService import EmployeeService
    from availability.AvailabilityRepository import AvailabilityRepository
    from availability.AvailabilityService import AvailabilityService
    
    def with_service(call):
        connection = get_db_connection()
        try:
            employee_service = EmployeeService(EmployeeRepository(connection))
            availability_service = AvailabilityService(AvailabilityRepository(connection), employee_service)
            return call(employee_service, availability_service)
        finally:
            connection.close()

    def load_shifts():
        connection = get_db_connection()
        try:
            employee_service = EmployeeService(EmployeeRepository(connection))
            availability_service = AvailabilityService(
                AvailabilityRepository(connection), employee_service)
            return [asdict(shift) for shift in availability_service.list_shifts()]
        finally:
            connection.close()

    def check_availability(employee_ids, date, shift_id):
        def check(_, service):
            snapshot = service.get_availability_snapshot(date, shift_id)
            return {
                employee_id for employee_id in employee_ids
                if service.is_employee_available(employee_id, date, shift_id, snapshot=snapshot)
            }
        return with_service(check)

    return AssistantData(
        load_employees=lambda: with_service(lambda es, _: es.list_employees()),
        load_roles=lambda: with_service(lambda es, _: es.list_roles()),
        load_qualifications=lambda: with_service(
            lambda es, _: es.list_qualifications()),
        load_availability=lambda: with_service(
            lambda _, avs: [asdict(row) for row in avs.get_availability()]),
        check_availability=check_availability,
        load_shifts=load_shifts,
    )
