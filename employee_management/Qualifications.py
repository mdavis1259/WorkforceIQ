from dataclasses import dataclass

@dataclass(frozen=True)
class Qualification:
    qualification_id: int
    qualification_name: str

    required_fields = {
        "qualification_id",
        "qualification_name"
    }