from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).with_name("student.db")

STUDENTS = [
    ("Rayan Khan", "rayan@example.com", "Data Science", "A", 3, 99, "Delhi"),
    ("Ajinkya Patil", "ajinkya@example.com", "Full Stack", "A", 3, 95, "Pune"),
    ("Naveen Reddy", "naveen@example.com", "UI/UX", "A", 2, 29, "Hyderabad"),
    ("Aarav Shah", "aarav@example.com", "Machine Learning", "B", 4, 90, "Mumbai"),
    ("Meera Iyer", "meera@example.com", "Analytics", "B", 2, 88, "Chennai"),
    ("Sara Ahmed", "sara@example.com", "Data Science", "C", 1, 76, "Bangalore"),
]

COURSES = [
    ("DS101", "Python for Data Science", "Data Science", 4, "Dr. Nair", 1),
    ("FS201", "React and APIs", "Full Stack", 4, "Ms. Kapoor", 1),
    ("UX110", "Design Systems", "Design", 3, "Mr. Ali", 1),
    ("ML310", "Applied Machine Learning", "AI", 4, "Dr. Verma", 1),
    ("AN120", "Business Analytics", "Analytics", 3, "Dr. Sen", 1),
]

ENROLLMENTS = [
    ("rayan@example.com", "DS101", "Fall 2025", "Completed", "A"),
    ("rayan@example.com", "AN120", "Fall 2025", "Completed", "A"),
    ("ajinkya@example.com", "FS201", "Fall 2025", "Completed", "A"),
    ("ajinkya@example.com", "UX110", "Fall 2025", "Completed", "B+"),
    ("naveen@example.com", "UX110", "Fall 2025", "Completed", "C"),
    ("aarav@example.com", "ML310", "Fall 2025", "Completed", "A"),
    ("meera@example.com", "AN120", "Fall 2025", "Completed", "A-"),
    ("meera@example.com", "DS101", "Fall 2025", "Enrolled", None),
    ("sara@example.com", "DS101", "Fall 2025", "Enrolled", None),
    ("sara@example.com", "AN120", "Fall 2025", "Enrolled", None),
]

ATTENDANCE = [
    ("rayan@example.com", "DS101", "Fall 2025", "2026-04-01", "Present", "On time"),
    ("rayan@example.com", "AN120", "Fall 2025", "2026-04-01", "Present", "On time"),
    ("ajinkya@example.com", "FS201", "Fall 2025", "2026-04-01", "Late", "Joined 10 minutes late"),
    ("ajinkya@example.com", "UX110", "Fall 2025", "2026-04-01", "Present", "Excellent participation"),
    ("naveen@example.com", "UX110", "Fall 2025", "2026-04-01", "Absent", "No update"),
    ("aarav@example.com", "ML310", "Fall 2025", "2026-04-01", "Present", "Led discussion"),
    ("meera@example.com", "AN120", "Fall 2025", "2026-04-01", "Present", "Shared dashboard"),
    ("sara@example.com", "DS101", "Fall 2025", "2026-04-01", "Present", "Active in lab"),
]


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database(db_path: Path | str = DB_PATH) -> None:
    with get_connection(db_path) as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                student_id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                program TEXT NOT NULL,
                section TEXT NOT NULL,
                year_level INTEGER NOT NULL CHECK(year_level BETWEEN 1 AND 4),
                marks INTEGER NOT NULL CHECK(marks BETWEEN 0 AND 100),
                city TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS courses (
                course_id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_code TEXT NOT NULL UNIQUE,
                course_name TEXT NOT NULL,
                department TEXT NOT NULL,
                credits INTEGER NOT NULL CHECK(credits BETWEEN 1 AND 6),
                instructor TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1))
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS enrollments (
                enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                course_id INTEGER NOT NULL,
                semester TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('Enrolled', 'Completed', 'Dropped')),
                grade TEXT,
                enrolled_on TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, course_id, semester),
                FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE,
                FOREIGN KEY(course_id) REFERENCES courses(course_id) ON DELETE CASCADE
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
                enrollment_id INTEGER NOT NULL,
                session_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('Present', 'Absent', 'Late')),
                notes TEXT,
                UNIQUE(enrollment_id, session_date),
                FOREIGN KEY(enrollment_id) REFERENCES enrollments(enrollment_id) ON DELETE CASCADE
            )
            """
        )

        cursor.executemany(
            """
            INSERT OR IGNORE INTO students (
                full_name, email, program, section, year_level, marks, city
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            STUDENTS,
        )
        cursor.executemany(
            """
            INSERT OR IGNORE INTO courses (
                course_code, course_name, department, credits, instructor, active
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            COURSES,
        )

        connection.commit()

        student_ids = {
            row["email"]: row["student_id"]
            for row in cursor.execute("SELECT student_id, email FROM students")
        }
        course_ids = {
            row["course_code"]: row["course_id"]
            for row in cursor.execute("SELECT course_id, course_code FROM courses")
        }

        for student_email, course_code, semester, status, grade in ENROLLMENTS:
            cursor.execute(
                """
                INSERT OR IGNORE INTO enrollments (
                    student_id, course_id, semester, status, grade
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    student_ids[student_email],
                    course_ids[course_code],
                    semester,
                    status,
                    grade,
                ),
            )

        connection.commit()

        enrollment_ids = {
            (row["student_id"], row["course_id"], row["semester"]): row["enrollment_id"]
            for row in cursor.execute(
                "SELECT enrollment_id, student_id, course_id, semester FROM enrollments"
            )
        }

        for student_email, course_code, semester, session_date, status, notes in ATTENDANCE:
            enrollment_id = enrollment_ids[
                (student_ids[student_email], course_ids[course_code], semester)
            ]
            cursor.execute(
                """
                INSERT OR IGNORE INTO attendance (
                    enrollment_id, session_date, status, notes
                ) VALUES (?, ?, ?, ?)
                """,
                (enrollment_id, session_date, status, notes),
            )


def get_schema_text(db_path: Path | str = DB_PATH) -> str:
    with get_connection(db_path) as connection:
        cursor = connection.cursor()
        lines: list[str] = []
        allowed_tables = {"students", "courses", "enrollments", "attendance"}
        table_names = [
            row[0]
            for row in cursor.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            )
            if row[0] in allowed_tables
        ]
        for table_name in table_names:
            lines.append(f"Table: {table_name}")
            for column in cursor.execute(f"PRAGMA table_info({table_name})"):
                lines.append(
                    f"  - {column['name']} ({column['type']})"
                )
            foreign_keys = list(cursor.execute(f"PRAGMA foreign_key_list({table_name})"))
            if foreign_keys:
                lines.append("  Foreign keys:")
                for foreign_key in foreign_keys:
                    lines.append(
                        f"    - {foreign_key['from']} -> {foreign_key['table']}.{foreign_key['to']}"
                    )
            lines.append("")
        return "\n".join(lines).strip()


def get_database_overview(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        cursor = connection.cursor()
        overview: list[dict[str, Any]] = []
        table_names = [
            row[0]
            for row in cursor.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            )
        ]
        for table_name in table_names:
            count = cursor.execute(f"SELECT COUNT(*) FROM [{table_name}]").fetchone()[0]
            overview.append({"table": table_name, "rows": count})
        return overview


def execute_read_only_query(sql: str, db_path: Path | str = DB_PATH) -> tuple[list[str], list[dict[str, Any]]]:
    with get_connection(db_path) as connection:
        cursor = connection.cursor()
        cursor.execute(sql)
        rows = cursor.fetchall()
        columns = [description[0] for description in cursor.description] if cursor.description else []
        return columns, [dict(row) for row in rows]