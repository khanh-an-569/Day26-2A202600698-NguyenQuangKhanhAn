import os
import sqlite3

# Define database file path
DB_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DB_DIR, "school.db")

SCHEMA_SQL = """
DROP TABLE IF EXISTS enrollments;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS courses;

CREATE TABLE students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    cohort TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    instructor TEXT NOT NULL
);

CREATE TABLE enrollments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    score REAL,
    FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
);
"""

SEED_SQL = """
INSERT INTO students (name, cohort) VALUES 
('Alice', 'A1'),
('Bob', 'A1'),
('Charlie', 'B2'),
('Diana', 'B2'),
('Ethan', 'A1'),
('Fiona', 'C3');

INSERT INTO courses (title, instructor) VALUES 
('Python 101', 'Dr. Smith'),
('Database Systems', 'Prof. Jones'),
('Machine Learning', 'Dr. Adams');

INSERT INTO enrollments (student_id, course_id, score) VALUES 
(1, 1, 95.5),
(1, 2, 88.0),
(2, 1, 72.0),
(3, 2, 91.0),
(4, 3, 85.0),
(5, 1, 89.0),
(5, 3, 94.5);
"""


def create_database(db_path=DB_PATH):
    """
    Initializes the SQLite database with schema and seed data.
    """
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.executescript(SCHEMA_SQL)
        cursor.executescript(SEED_SQL)
        conn.commit()
        print(f"Database successfully initialized at: {db_path}")
        return db_path
    except Exception as e:
        conn.rollback()
        print(f"Error initializing database: {e}")
        raise e
    finally:
        conn.close()


if __name__ == "__main__":
    create_database()
