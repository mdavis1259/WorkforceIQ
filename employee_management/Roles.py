from dataclasses import dataclass

@dataclass(frozen=True)
class Role:
    role_id: int
    role_name: str
    system_role_id: int

    required_fields = {
        "role_id",
        "role_name",
        "system_role_id"
    }