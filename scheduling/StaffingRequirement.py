from dataclasses import (dataclass, fields)

@dataclass(frozen=True)
class StaffingRequirement:
    requirement_id: int = None
    workday_id: int = None
    shift_id: int = None
    role_id: int = None
    role_name: str = ""
    required_count: int = 0

    def __getitem__(self, key):
        return getattr(self, key)
