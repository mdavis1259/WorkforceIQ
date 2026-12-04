from dataclasses import dataclass

@dataclass(frozen=True)
class Employee:
    employee_id: int
    role_id: int
    first_name: str
    last_name: str
    hourly_rate: float
    max_hours_per_week: int = 40
    preferred_hours_per_week: int = 32
    active: bool = True
    qualification_ids: tuple[int, ...] = ()

    required_fields = {
        "employee_id",
        "role_id",
        "first_name",
        "last_name",
        "hourly_rate"
    }

    def to_dict(self, include_rate=True):
        """Return JSON-ready fields, optionally omitting the hourly rate."""
        data = {
            "employee_id": self.employee_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "role_id": self.role_id,
            "max_hours_per_week": self.max_hours_per_week,
            "preferred_hours_per_week": self.preferred_hours_per_week,
            "active": self.active,
            "qualification_ids": list(self.qualification_ids),
        }
        if include_rate:
            data["hourly_rate"] = self.hourly_rate
        return data
