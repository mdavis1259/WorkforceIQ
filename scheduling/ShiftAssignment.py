from dataclasses import (dataclass, fields)

@dataclass(frozen=True)
class ShiftAssignment:
    assignment_id: int = None
    schedule_id: int = None
    employee_id: int = None
    employee_name: str = ""
    role_id: int = None
    role_name: str = ""
    shift_id: int = None
    schedule_date: str = ""
    hours: float = 0

    def __getitem__(self, key):
        return getattr(self, key)
