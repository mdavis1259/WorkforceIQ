"""
Scheduling Repository

Per the WorkforceIQ SDS, repositories own all
database access and SQL for their module.

Scheduling owns:

    - Schedules
    - Staffing Requirements
    - Shift Assignments
"""
from scheduling.ShiftAssignment import ShiftAssignment
from scheduling.StaffingRequirement import StaffingRequirement
from scheduling.Schedule import Schedule

class SchedulingRepository:

    def __init__(self, conn):
        self.conn = conn

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    # ===============================================
    # STAFFING REQUIREMENTS
    # ===============================================

    def get_staffing_requirements(self):

        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT
                sr.*,
                r.role_name
            FROM StaffingRequirements sr
            JOIN Roles r
                ON sr.role_id = r.role_id
            ORDER BY
                sr.workday_id,
                sr.shift_id,
                sr.role_id
        """)
        return [
            StaffingRequirement(
                requirement_id=row["requirement_id"],
                workday_id=row["workday_id"],
                shift_id=row["shift_id"],
                role_id=row["role_id"],
                role_name=row["role_name"],
                required_count=row["required_count"]
            )
            for row in cursor.fetchall()
        ]

    def get_staffing_requirements_by_shift(self, workday_id, shift_id):
    
            cursor = self.conn.cursor()
    
            cursor.execute("""
                SELECT
                    sr.*,
                    r.role_name
                FROM StaffingRequirements sr
                JOIN Roles r
                    ON sr.role_id = r.role_id
                WHERE sr.workday_id = ?
                AND sr.shift_id = ?
                ORDER BY
                    sr.workday_id,
                    sr.shift_id,
                    sr.role_id
            """, (workday_id, shift_id))
            return [
                StaffingRequirement(
                    requirement_id=row["requirement_id"],
                    workday_id=row["workday_id"],
                    shift_id=row["shift_id"],
                    role_id=row["role_id"],
                    role_name=row["role_name"],
                    required_count=row["required_count"]
                )
                for row in cursor.fetchall()
            ]

    def get_staffing_requirement_by_id(
        self,
        requirement_id
    ):
        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT
                sr.*,
                r.role_name
            FROM StaffingRequirements sr
            JOIN Roles r
                ON sr.role_id = r.role_id
            WHERE requirement_id = ?
        """, (requirement_id,))

        row = cursor.fetchone()

        if row is None:
            return None

        return StaffingRequirement(
            requirement_id=row["requirement_id"],
            workday_id=row["workday_id"],
            shift_id=row["shift_id"],
            role_id=row["role_id"],
            role_name=row["role_name"],
            required_count=row["required_count"]
        )

    def staffing_requirement_exists(self, workday_id, shift_id, role_id):

        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT *
            FROM StaffingRequirements
            WHERE workday_id = ?
            AND shift_id = ?
            AND role_id = ?       
        """, (workday_id, shift_id, role_id))

        return cursor.fetchone() is not None
    

    def create_staffing_requirement(
        self,
        workday_id,
        shift_id,
        role_id,
        required_count
    ):

        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT INTO StaffingRequirements(
                workday_id,
                shift_id,
                role_id,
                required_count
            )
            VALUES (?, ?, ?, ?)
        """, (
            workday_id,
            shift_id,
            role_id,
            required_count
        ))

        self.conn.commit()

        return self.get_staffing_requirement_by_id(cursor.lastrowid)

    def update_staffing_required_count(
        self,
        requirement_id,
        required_count
    ):

        cursor = self.conn.cursor()

        cursor.execute("""
            UPDATE StaffingRequirements
            SET required_count = ?
            WHERE requirement_id = ?
        """, (
            required_count,
            requirement_id
        ))

        self.conn.commit()

    def delete_staffing_requirement(self, requirement_id):

        cursor = self.conn.cursor()

        cursor.execute("""
            DELETE
            FROM StaffingRequirements
            WHERE requirement_id = ?
        """, (requirement_id,))

        self.conn.commit()

    # =====================================================
    # SCHEDULES
    # =====================================================
    def create_schedule(self, week_start, status="Draft", commit=True):
        
        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT INTO Schedules(
                week_start,
                status
            )
            VALUES (?, ?)
        """, (
            week_start,
            status
        ))

        if commit:
            self.conn.commit()

        return self.get_schedule_by_id(cursor.lastrowid)

    def get_schedule_by_id(self, schedule_id):
        
        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT *
            FROM Schedules
            WHERE schedule_id = ?
        """, (schedule_id,))

        row = cursor.fetchone()

        if row is None:
            return None

        return Schedule(
            schedule_id=row["schedule_id"],
            week_start=row["week_start"],
            status=row["status"]
        )

    def get_schedule_by_week(self, week_start):
        
        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT *
            FROM Schedules
            WHERE week_start = ?
        """, (week_start,))

        row = cursor.fetchone()

        if row is None:
            return None

        return Schedule(
            schedule_id=row["schedule_id"],
            week_start=row["week_start"],
            status=row["status"]
        )

    def update_schedule_status(self, schedule_id, status):

        cursor = self.conn.cursor()

        cursor.execute("""
            UPDATE Schedules
            SET status = ?
            WHERE schedule_id = ?
        """, (status, schedule_id,))

        self.conn.commit()

    def delete_schedule(self, schedule_id):

        cursor = self.conn.cursor()

        cursor.execute("""
            DELETE FROM Schedules
            WHERE schedule_id = ?
        """, (schedule_id,))

        self.conn.commit()


    # ===============================================
    # ASSIGNMENTS
    # ===============================================
    
    def create_shift_assignment(
        self,
        schedule_id,
        employee_id,
        employee_name,
        role_id,
        role_name,
        shift_id,
        schedule_date,
        hours,
        commit=True,
    ):
        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT INTO ShiftAssignments(
                schedule_id,
                employee_id,
                employee_name,
                role_id,
                role_name,
                shift_id,
                schedule_date,
                hours
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            schedule_id,
            employee_id,
            employee_name,
            role_id,
            role_name,
            shift_id,
            schedule_date,
            hours
        ))

        if commit:
            self.conn.commit()

    def get_shift_assignments(self, schedule_id):
        
        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT *
            FROM ShiftAssignments sa
            WHERE schedule_id = ?
        """, (schedule_id,))

        return [
            ShiftAssignment(
                assignment_id=row["assignment_id"],
                schedule_id=row["schedule_id"],
                employee_id=row["employee_id"],
                employee_name=f"row{['first_name']} {['last_name']}",
                role_id=row["role_id"],
                role_name=row["role_name"],
                shift_id=row["shift_id"],
                schedule_date=row["schedule_date"],
                hours=row["hours"]
            )
            for row in cursor.fetchall()
        ]
    

    def get_assignments_for_shift(self, schedule_id, schedule_date, shift_id):
        
        cursor = self.conn.cursor()

        cursor.execute("""
            SELECT
                sa.*,
                e.first_name,
                e.last_name,
                r.role_name
            FROM ShiftAssignments sa
            JOIN Employees e
                ON sa.employee_id = e.employee_id
            JOIN Roles r
                ON sa.role_id = r.role_id
            WHERE schedule_id = ?
            AND schedule_date = ?
            AND shift_id = ?
        """, (schedule_id, schedule_date, shift_id,))

        return [
            ShiftAssignment(
                assignment_id=row["assignment_id"],
                schedule_id=row["schedule_id"],
                employee_id=row["employee_id"],
                employee_name=f"{row['first_name']} {row['last_name']}",
                role_id=row["role_id"],
                role_name=row["role_name"],
                shift_id=row["shift_id"],
                schedule_date=row["schedule_date"],
                hours=row["hours"]
            )
            for row in cursor.fetchall()
        ]

    def update_shift_assignment(self, assignment_id, role_id, employee_id):

        cursor = self.conn.cursor()

        cursor.execute("""
            UPDATE ShiftAssignments
            SET employee_id = ?
            WHERE assignment_id = ?
            AND role_id = ?
            """, (employee_id, assignment_id, role_id,))

        self.conn.commit()

    def delete_shift_assignments(self, schedule_id, shift_id, schedule_date, commit=True):
        
        cursor = self.conn.cursor()

        cursor.execute("""
            DELETE FROM ShiftAssignments
            WHERE schedule_id = ?
            AND shift_id = ?
            AND schedule_date = ?
        """, (schedule_id, shift_id, schedule_date,))

        if commit:
            self.conn.commit()

    def delete_shift_assignment_by_id(self, assignment_id):

        cursor = self.conn.cursor()

        cursor.execute("""
            DELETE FROM ShiftAssignments
            WHERE assignment_id = ?
        """, (assignment_id,))
        
        self.conn.commit()

# TODO: Compatibility Methods to remove after refactor
    def update_staffing_requirement(self, requirement_id, required_count):
        return self.update_staffing_required_count(requirement_id, required_count)

    def get_employee_hours_for_week(self, employee_id, week_start):

        cursor = self.conn.cursor()

        hours = cursor.execute("""
            SELECT COALESCE(
                SUM(hours),
                0
            )
            FROM ShiftAssignments
            WHERE employee_id = ?
            AND schedule_date >= ?
            AND schedule_date <= date(?, '+6 days'
            )
        """, (
            employee_id, 
            week_start, 
            week_start
        ))

        row = cursor.fetchone()

        return row[0] if row else 0

    def has_overlapping_assignment(self, employee_id, schedule_date, shift_id):

        cursor = self.conn.cursor()

        # Candidate shift
        cursor.execute("""
            SELECT start_time, end_time
            FROM Shifts
            WHERE shift_id = ?
        """, (shift_id,))

        candidate_shift = cursor.fetchone()

        if candidate_shift is None:
            return False

        candidate_start = candidate_shift["start_time"]
        candidate_end = candidate_shift["end_time"]

        # Existing assignments for same employee/date
        cursor.execute("""
            SELECT
                s.start_time,
                s.end_time
            FROM ShiftAssignments sa
            JOIN Shifts s
                ON s.shift_id = sa.shift_id
            WHERE sa.employee_id = ?
            AND sa.schedule_date = ?
        """, (employee_id, schedule_date))

        assignments = cursor.fetchall()

        for assignment in assignments:
            existing_start = assignment["start_time"]
            existing_end = assignment["end_time"]

            if (candidate_start < existing_end and candidate_end > existing_start):
                return True
        
        return False