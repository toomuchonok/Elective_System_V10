"""Создание и синхронизация SQLite-БД системы управления факультативами.

Запуск: python create_database.py
По умолчанию данные берутся из elective_system_data.json рядом со скриптом.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any
from contextlib import closing

BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "elective_system_data.json"
DB_PATH = BASE_DIR / "elective_system.db"

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY,
    last_name TEXT NOT NULL,
    first_name TEXT NOT NULL,
    patronymic TEXT NOT NULL,
    group_name TEXT NOT NULL,
    address TEXT NOT NULL,
    phone TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS teachers (
    id INTEGER PRIMARY KEY,
    last_name TEXT NOT NULL,
    first_name TEXT NOT NULL,
    patronymic TEXT NOT NULL,
    department TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS electives (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    teacher_id INTEGER NOT NULL REFERENCES teachers(id),
    min_hours INTEGER NOT NULL CHECK (min_hours > 0),
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS semesters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    elective_id INTEGER NOT NULL REFERENCES electives(id) ON DELETE CASCADE,
    semester_number INTEGER NOT NULL CHECK (semester_number > 0),
    year INTEGER NOT NULL,
    lectures INTEGER NOT NULL DEFAULT 0 CHECK (lectures >= 0),
    practices INTEGER NOT NULL DEFAULT 0 CHECK (practices >= 0),
    labs INTEGER NOT NULL DEFAULT 0 CHECK (labs >= 0),
    UNIQUE(elective_id, semester_number)
);
CREATE TABLE IF NOT EXISTS enrollments (
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    elective_id INTEGER NOT NULL REFERENCES electives(id) ON DELETE CASCADE,
    enrolled_at TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(student_id, elective_id)
);
CREATE TABLE IF NOT EXISTS grades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    elective_id INTEGER NOT NULL,
    semester INTEGER NOT NULL CHECK (semester > 0),
    grade INTEGER NOT NULL CHECK (grade BETWEEN 1 AND 5),
    grade_date TEXT NOT NULL,
    FOREIGN KEY(student_id, elective_id) REFERENCES enrollments(student_id, elective_id)
        ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS users (
    login TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    person_id INTEGER,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_students_group ON students(group_name);
CREATE INDEX IF NOT EXISTS idx_electives_teacher ON electives(teacher_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_elective ON enrollments(elective_id);
CREATE INDEX IF NOT EXISTS idx_grades_student_course ON grades(student_id, elective_id, id);
"""


def _validate_source(data: dict[str, Any]) -> None:
    required = {"students", "teachers", "electives", "grades", "users", "required_hours"}
    missing = required - set(data)
    if missing:
        raise ValueError("В JSON отсутствуют разделы: " + ", ".join(sorted(missing)))
    if not isinstance(data["students"], dict) or not isinstance(data["teachers"], dict):
        raise ValueError("Разделы students и teachers должны быть объектами")
    if not isinstance(data["electives"], dict) or not isinstance(data["grades"], list):
        raise ValueError("Некорректная структура факультативов или оценок")


def sync_database(data: dict[str, Any], db_path: str | Path = DB_PATH) -> Path:
    """Полностью обновляет аналитическую SQLite-копию из текущих данных приложения."""
    _validate_source(data)
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as con:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(SCHEMA)
        # Удаление выполняется в порядке, учитывающем внешние ключи.
        for table in ("grades", "enrollments", "semesters", "electives", "students", "teachers", "users", "settings"):
            con.execute(f"DELETE FROM {table}")

        for key, s in data["students"].items():
            con.execute(
                "INSERT INTO students VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (int(s.get("id", key)), s["last_name"], s["first_name"], s.get("patronymic", ""),
                 s.get("group", ""), s.get("address", ""), s.get("phone", ""), int(bool(s.get("is_active", True))))
            )
        for key, t in data["teachers"].items():
            con.execute(
                "INSERT INTO teachers VALUES (?, ?, ?, ?, ?, ?)",
                (int(t.get("id", key)), t["last_name"], t["first_name"], t.get("patronymic", ""),
                 t.get("department", ""), int(bool(t.get("is_active", True))))
            )
        for key, e in data["electives"].items():
            eid = int(e.get("id", key))
            con.execute(
                "INSERT INTO electives VALUES (?, ?, ?, ?, ?, ?, ?)",
                (eid, e["name"], e.get("description", ""), int(e["teacher_id"]), int(e["min_hours"]),
                 int(e["capacity"]), int(bool(e.get("is_active", True))))
            )
            for sem in e.get("semesters", []):
                con.execute(
                    "INSERT INTO semesters(elective_id, semester_number, year, lectures, practices, labs) VALUES (?, ?, ?, ?, ?, ?)",
                    (eid, int(sem["semester_number"]), int(sem["year"]), int(sem["lectures"]),
                     int(sem["practices"]), int(sem["labs"]))
                )
        # Enrollment is normalized from both legacy arrays. Elective.students is authoritative
        # where available; the student.electives list is also included to avoid losing links.
        links = set()
        for skey, s in data["students"].items():
            sid = int(s.get("id", skey))
            links.update((sid, int(eid)) for eid in s.get("electives", []))
        for ekey, e in data["electives"].items():
            eid = int(e.get("id", ekey))
            links.update((int(sid), eid) for sid in e.get("students", []))
        for sid, eid in sorted(links):
            con.execute("INSERT OR IGNORE INTO enrollments(student_id, elective_id) VALUES (?, ?)", (sid, eid))
        for g in data["grades"]:
            con.execute(
                "INSERT INTO grades(student_id, elective_id, semester, grade, grade_date) VALUES (?, ?, ?, ?, ?)",
                (int(g["student_id"]), int(g["elective_id"]), int(g["semester"]), int(g["grade"]), str(g["date"]))
            )
        for login, u in data["users"].items():
            con.execute("INSERT INTO users VALUES (?, ?, ?, ?)",
                        (login, u["role"], u.get("person_id"), u["password_hash"]))
        con.execute("INSERT INTO settings(name, value) VALUES ('required_hours', ?)", (str(int(data.get("required_hours", 60))),))
        con.commit()
    return path


def database_summary(db_path: str | Path = DB_PATH) -> dict[str, int]:
    with closing(sqlite3.connect(db_path)) as con:
        return {name: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for name, table in [("Студенты", "students"), ("Преподаватели", "teachers"),
                                    ("Факультативы", "electives"), ("Записи", "enrollments"),
                                    ("Семестры", "semesters"), ("Оценки", "grades"),
                                    ("Пользователи", "users")]}


def main() -> None:
    parser = argparse.ArgumentParser(description="Создание SQLite-базы системы управления факультативами")
    parser.add_argument("--json", default=str(JSON_PATH), help="Путь к исходному JSON")
    parser.add_argument("--db", default=str(DB_PATH), help="Путь к SQLite-файлу")
    args = parser.parse_args()
    source = Path(args.json)
    if not source.exists():
        raise SystemExit(f"Не найден исходный файл: {source}")
    data = json.loads(source.read_text(encoding="utf-8"))
    path = sync_database(data, args.db)
    print("БАЗА ДАННЫХ УСПЕШНО СОЗДАНА")
    print(f"Файл: {path}")
    for label, count in database_summary(path).items():
        print(f"{label}: {count}")


if __name__ == "__main__":
    main()
