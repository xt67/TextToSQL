import os
import sqlite3
import tempfile
from pathlib import Path

import pytest


@pytest.fixture
def test_db():
    """Create a temporary test database."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
        db_path = tmp.name

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            marks INTEGER
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_name TEXT NOT NULL,
            credits INTEGER
        )
    """)

    cursor.executemany(
        "INSERT INTO students (name, marks) VALUES (?, ?)",
        [("Alice", 95), ("Bob", 85), ("Charlie", 90)],
    )
    cursor.executemany(
        "INSERT INTO courses (course_name, credits) VALUES (?, ?)",
        [("Python", 4), ("SQL", 3)],
    )

    conn.commit()
    conn.close()

    yield db_path

    try:
        os.unlink(db_path)
    except PermissionError:
        pass


@pytest.fixture
def app_imports():
    """Import app functions."""
    import sys
    import importlib.util

    spec = importlib.util.spec_from_file_location("app", Path(__file__).parent.parent / "app.py")
    app = importlib.util.module_from_spec(spec)
    sys.modules["app"] = app
    spec.loader.exec_module(app)

    return app


class TestSQLValidation:
    """Test SQL safety validation."""

    def test_is_safe_select_valid(self, app_imports):
        """Test valid SELECT queries are accepted."""
        from app import is_safe_select

        assert is_safe_select("SELECT * FROM students") is True
        assert is_safe_select("SELECT name, marks FROM students") is True
        assert is_safe_select("WITH cte AS (SELECT 1) SELECT * FROM cte") is True
        assert is_safe_select("select * from students") is True

    def test_is_safe_select_invalid(self, app_imports):
        """Test invalid queries are rejected."""
        from app import is_safe_select

        assert is_safe_select("INSERT INTO students VALUES (1, 'Test', 50)") is False
        assert is_safe_select("UPDATE students SET marks = 100") is False
        assert is_safe_select("DELETE FROM students") is False
        assert is_safe_select("DROP TABLE students") is False


class TestSchemaExtraction:
    """Test database schema extraction."""

    def test_get_schema_text(self, test_db, app_imports):
        """Test schema text generation."""
        from app import get_schema_text

        schema = get_schema_text(test_db)

        assert "courses" in schema
        assert "course_name" in schema
        assert "credits" in schema

    def test_get_database_overview(self, test_db, app_imports):
        """Test database overview."""
        from app import get_database_overview

        overview = get_database_overview(test_db)

        assert len(overview) >= 1

        tables = {item["table"]: item["rows"] for item in overview}
        assert "courses" in tables
        assert tables["courses"] == 2


class TestQueryExecution:
    """Test query execution."""

    def test_execute_read_only_query_select(self, test_db, app_imports):
        """Test SELECT query execution."""
        from app import execute_read_only_query

        columns, rows = execute_read_only_query(
            "SELECT name, marks FROM students ORDER BY marks DESC",
            test_db
        )

        assert columns == ["name", "marks"]
        assert len(rows) == 3
        assert rows[0]["name"] == "Alice"
        assert rows[0]["marks"] == 95

    def test_execute_read_only_query_with(self, test_db, app_imports):
        """Test CTE query execution."""
        from app import execute_read_only_query

        columns, rows = execute_read_only_query(
            """
            WITH high_marks AS (
                SELECT name FROM students WHERE marks > 85
            )
            SELECT * FROM high_marks
            """,
            test_db
        )

        assert len(rows) == 2

    def test_execute_read_only_query_aggregate(self, test_db, app_imports):
        """Test aggregate query."""
        from app import execute_read_only_query

        columns, rows = execute_read_only_query(
            "SELECT AVG(marks) as avg_marks FROM students",
            test_db
        )

        assert "avg_marks" in columns
        assert rows[0]["avg_marks"] == 90.0


class TestCSVExport:
    """Test CSV export functionality."""

    def test_to_csv(self, app_imports):
        """Test CSV conversion."""
        from app import to_csv

        rows = [
            {"name": "Alice", "marks": 95},
            {"name": "Bob", "marks": 85},
        ]

        csv_data = to_csv(rows)
        assert b"name,marks" in csv_data
        assert b"Alice,95" in csv_data
        assert b"Bob,85" in csv_data

    def test_to_csv_empty(self, app_imports):
        """Test CSV with empty data."""
        from app import to_csv

        csv_data = to_csv([])
        assert csv_data == b""


class TestSQLCleaning:
    """Test SQL text cleaning."""

    def test_clean_sql(self, app_imports):
        """Test SQL cleanup."""
        from app import _clean_sql

        assert _clean_sql("SELECT * FROM students") == "SELECT * FROM students"
        assert _clean_sql("```sql\nSELECT * FROM students\n```") == "SELECT * FROM students"
        assert _clean_sql("  SELECT * FROM students;  ") == "SELECT * FROM students"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])