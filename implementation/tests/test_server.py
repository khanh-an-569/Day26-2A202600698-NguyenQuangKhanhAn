import os
import sys
import tempfile
import sqlite3
import unittest

# Ensure implementation folder is in the python path for importing modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import SQLiteAdapter, ValidationError
from init_db import SCHEMA_SQL, SEED_SQL


class TestSQLiteAdapter(unittest.TestCase):
    def setUp(self):
        # Create a temporary database file for isolation
        self.db_fd, self.db_file = tempfile.mkstemp()
        os.close(self.db_fd)  # Close the file descriptor immediately so Windows doesn't lock it
        conn = sqlite3.connect(self.db_file)
        conn.executescript(SCHEMA_SQL)
        conn.executescript(SEED_SQL)
        conn.commit()
        conn.close()
        self.adapter = SQLiteAdapter(self.db_file)

    def tearDown(self):
        try:
            os.unlink(self.db_file)
        except Exception:
            pass

    def test_list_tables(self):
        tables = self.adapter.list_tables()
        self.assertIn("students", tables)
        self.assertIn("courses", tables)
        self.assertIn("enrollments", tables)
        self.assertEqual(len(tables), 3)

    def test_get_table_schema(self):
        schema = self.adapter.get_table_schema("students")
        self.assertIn("id", schema)
        self.assertIn("name", schema)
        self.assertIn("cohort", schema)
        self.assertTrue(schema["id"]["pk"])
        self.assertEqual(schema["name"]["type"], "TEXT")

    def test_search_all(self):
        rows = self.adapter.search("students")
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0]["name"], "Alice")

    def test_search_with_filter(self):
        rows = self.adapter.search("students", filters={"cohort": "B2"})
        self.assertEqual(len(rows), 2)
        names = {r["name"] for r in rows}
        self.assertEqual(names, {"Charlie", "Diana"})

    def test_search_with_complex_filter(self):
        filters = [
            {"column": "cohort", "operator": "=", "value": "A1"},
            {"column": "name", "operator": "like", "value": "A%"}
        ]
        rows = self.adapter.search("students", filters=filters)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Alice")

    def test_search_with_in_operator(self):
        filters = [
            {"column": "id", "operator": "in", "value": [1, 3, 5]}
        ]
        rows = self.adapter.search("students", filters=filters)
        self.assertEqual(len(rows), 3)
        ids = {r["id"] for r in rows}
        self.assertEqual(ids, {1, 3, 5})

    def test_search_sorting(self):
        rows = self.adapter.search("students", order_by="name", descending=True)
        self.assertEqual(rows[0]["name"], "Fiona")
        self.assertEqual(rows[-1]["name"], "Alice")

    def test_search_pagination(self):
        rows = self.adapter.search("students", limit=2, offset=1, order_by="id")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["name"], "Bob")
        self.assertEqual(rows[1]["name"], "Charlie")

    def test_insert_valid(self):
        new_row = self.adapter.insert("students", {"name": "TestStudent", "cohort": "T1"})
        self.assertIsNotNone(new_row["id"])
        self.assertEqual(new_row["name"], "TestStudent")
        self.assertEqual(new_row["cohort"], "T1")

        rows = self.adapter.search("students", filters={"name": "TestStudent"})
        self.assertEqual(len(rows), 1)

    def test_insert_invalid_col(self):
        with self.assertRaises(ValidationError):
            self.adapter.insert("students", {"name": "TestStudent", "invalid_col": "value"})

    def test_aggregate_count(self):
        res = self.adapter.aggregate("students", "count")
        self.assertEqual(res[0]["value"], 6)

    def test_aggregate_avg(self):
        res = self.adapter.aggregate("enrollments", "avg", "score")
        self.assertTrue(87.8 <= res[0]["value"] <= 87.9)

    def test_aggregate_group_by(self):
        res = self.adapter.aggregate("enrollments", "avg", "score", group_by="course_id")
        self.assertEqual(len(res), 3)
        self.assertIn("course_id", res[0])
        self.assertIn("value", res[0])

    def test_validation_errors(self):
        with self.assertRaisesRegex(ValidationError, "does not exist"):
            self.adapter.search("invalid_table")

        with self.assertRaisesRegex(ValidationError, "does not exist"):
            self.adapter.search("students", columns=["invalid_col"])

        with self.assertRaisesRegex(ValidationError, "Unsupported filter operator"):
            self.adapter.search("students", filters=[{"column": "name", "operator": "INJECTION", "value": "A"}])


if __name__ == "__main__":
    unittest.main()
