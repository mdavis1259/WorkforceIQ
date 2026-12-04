"""Tests: the assistant knows every shift in the Shifts table, even when no
availability has been saved yet."""
import unittest

from assistant.AssistantData import AssistantData

SHIFTS = [
    {"shift_id": 1, "shift_name": "Morning Shift"},
    {"shift_id": 2, "shift_name": "Afternoon Shift"},
    {"shift_id": 3, "shift_name": "Evening Shift"},
]
AVAILABILITY = [
    {"employee_id": 7, "shift_id": 1, "availability": 1, "shift_name": "Morning Shift"},
    {"employee_id": 8, "shift_id": 1, "availability": 0, "shift_name": "Morning Shift"},
]


def make_data(shifts=None, availability=None):
    def check_availability(ids, day, shift_id):
        ids = set(ids)
        return {row["employee_id"] for row in (availability or [])
                if row["employee_id"] in ids and row["shift_id"] == shift_id
                and row["availability"] == 1}

    return AssistantData(
        load_employees=lambda: [],
        load_roles=lambda: [],
        load_qualifications=lambda: [],
        load_availability=lambda: availability or [],
        check_availability=check_availability,
        load_shifts=shifts)


class ShiftNamesTests(unittest.TestCase):
    def test_shifts_known_with_no_availability(self):
        data = make_data(shifts=lambda: SHIFTS, availability=[])
        self.assertEqual(data.shift_names(),
                         {1: "Morning Shift", 2: "Afternoon Shift", 3: "Evening Shift"})

    def test_shifts_without_availability_are_still_listed(self):
        data = make_data(shifts=lambda: SHIFTS, availability=AVAILABILITY)
        self.assertEqual(len(data.shift_names()), 3)

    def test_availability_answers_unchanged(self):
        data = make_data(shifts=lambda: SHIFTS, availability=AVAILABILITY)
        self.assertEqual(data.available_employee_ids([7, 8], "2026-11-20", 1), {7})
        self.assertEqual(data.available_employee_ids([7, 8], "2026-11-20", 3), set())

    def test_old_behavior_without_shift_loader(self):
        data = make_data(shifts=None, availability=AVAILABILITY)
        self.assertEqual(data.shift_names(), {1: "Morning Shift"})
        self.assertEqual(make_data().shift_names(), {})


if __name__ == "__main__":
    unittest.main()
