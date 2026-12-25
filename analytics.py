"""Безопасный аналитический поиск по нескольким критериям в SQLite."""
from __future__ import annotations
from contextlib import closing
import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).with_name("elective_system.db")

# Названия полей в интерфейсе сопоставляются только с заранее разрешёнными SQL-выражениями.
FIELDS = {
    "Фамилия": ("s.last_name", "text"),
    "Имя": ("s.first_name", "text"),
    "Группа": ("s.group_name", "text"),
    "Телефон": ("s.phone", "text"),
    "Количество факультативов": ("st.course_count", "number"),
    "Общий объём часов": ("st.total_hours", "number"),
    "Средний балл": ("COALESCE(st.average_grade, 0)", "number"),
    "Выполнение минимального объёма": ("CASE WHEN st.total_hours >= st.required_hours THEN 1 ELSE 0 END", "boolean"),
    "Факультатив": ("EXISTS (SELECT 1 FROM enrollments ex JOIN electives ee ON ee.id=ex.elective_id WHERE ex.student_id=s.id AND ee.name LIKE ?)", "exists"),
    "Преподаватель": ("EXISTS (SELECT 1 FROM enrollments ex JOIN electives ee ON ee.id=ex.elective_id JOIN teachers tt ON tt.id=ee.teacher_id WHERE ex.student_id=s.id AND (tt.last_name || ' ' || tt.first_name || ' ' || tt.patronymic) LIKE ?)", "exists"),
    "Активность студента": ("s.is_active", "boolean"),
}
OPERATORS = {
    "Текст содержит": "contains",
    "Равно": "=",
    "Не равно": "!=",
    "Больше": ">",
    "Не меньше": ">=",
    "Меньше": "<",
    "Не больше": "<=",
}

BASE_QUERY = """
WITH latest_grades AS (
    SELECT student_id, elective_id, grade,
           ROW_NUMBER() OVER (PARTITION BY student_id, elective_id ORDER BY id DESC) AS rn
    FROM grades
), student_stats AS (
    SELECT s.id,
           COUNT(DISTINCT en.elective_id) AS course_count,
           COALESCE(SUM(COALESCE(h.course_hours, 0)), 0) AS total_hours,
           AVG(lg.grade) AS average_grade,
           CAST((SELECT value FROM settings WHERE name='required_hours') AS INTEGER) AS required_hours
    FROM students s
    LEFT JOIN enrollments en ON en.student_id=s.id
    LEFT JOIN electives e ON e.id=en.elective_id
    LEFT JOIN (
        SELECT elective_id, SUM(lectures + practices + labs) AS course_hours
        FROM semesters GROUP BY elective_id
    ) h ON h.elective_id=e.id
    LEFT JOIN latest_grades lg ON lg.student_id=s.id AND lg.elective_id=e.id AND lg.rn=1
    GROUP BY s.id
)
SELECT s.id, s.last_name, s.first_name, s.patronymic, s.group_name, s.phone,
       st.course_count, st.total_hours, ROUND(COALESCE(st.average_grade, 0), 2) AS average_grade,
       CASE WHEN st.total_hours >= st.required_hours THEN 'Выполнено' ELSE 'Не выполнено' END AS plan_status,
       st.required_hours
FROM students s JOIN student_stats st ON st.id=s.id
"""


def _convert_value(field_type: str, operator_label: str, value: Any) -> Any:
    value = str(value).strip()
    if not value:
        raise ValueError("Заполните значение каждого условия поиска")
    if field_type == "number":
        try:
            return float(value.replace(",", "."))
        except ValueError as exc:
            raise ValueError("Для выбранного критерия необходимо числовое значение") from exc
    if field_type == "boolean":
        normalized = value.casefold()
        mapping = {"да": 1, "выполнено": 1, "активен": 1, "1": 1,
                   "нет": 0, "не выполнено": 0, "неактивен": 0, "0": 0}
        if normalized not in mapping:
            raise ValueError("Для логического критерия введите Да/Нет или 1/0")
        return mapping[normalized]
    return value


def search_students(criteria: list[dict[str, Any]] | None = None, join: str = "AND",
                    db_path: str | Path = DB_PATH) -> list[dict[str, Any]]:
    """Ищет студентов по произвольному списку условий (AND/OR).

    Каждый элемент criteria: {field: название поля, operator: название операции, value: значение}.
    SQL-имена полей берутся только из FIELDS, пользовательские значения передаются параметрами.
    """
    criteria = criteria or []
    if join not in ("AND", "OR"):
        raise ValueError("Допустимы только логические связки AND и OR")
    clauses, params = [], []
    for item in criteria:
        field = item.get("field")
        operator_label = item.get("operator", "Равно")
        value = item.get("value", "")
        if field not in FIELDS:
            raise ValueError(f"Неизвестный критерий: {field}")
        if operator_label not in OPERATORS:
            raise ValueError(f"Неизвестная операция: {operator_label}")
        expression, field_type = FIELDS[field]
        if field_type == "exists":
            if operator_label not in ("Текст содержит", "Равно"):
                raise ValueError("Для факультатива и преподавателя используйте «Текст содержит» или «Равно»")
            if operator_label == "Текст содержит":
                clauses.append(expression)
                params.append(f"%{str(value).strip()}%")
            else:
                exact_expression = expression.replace(" LIKE ?", " = ?")
                clauses.append(exact_expression)
                params.append(str(value).strip())
            continue
        if field_type == "text" and operator_label not in ("Текст содержит", "Равно", "Не равно"):
            raise ValueError("Для текстового поля используйте «Текст содержит», «Равно» или «Не равно»")
        if field_type == "boolean" and operator_label not in ("Равно", "Не равно"):
            raise ValueError("Для логического поля используйте «Равно» или «Не равно»")
        converted = _convert_value(field_type, operator_label, value)
        op = OPERATORS[operator_label]
        if op == "contains":
            clauses.append(f"{expression} LIKE ?")
            params.append(f"%{converted}%")
        else:
            clauses.append(f"{expression} {op} ?")
            params.append(converted)
    sql = BASE_QUERY
    if clauses:
        sql += " WHERE " + f" {join} ".join(f"({c})" for c in clauses)
    sql += " ORDER BY s.last_name COLLATE NOCASE, s.first_name COLLATE NOCASE, s.id"
    with closing(sqlite3.connect(db_path)) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def analytics_summary(db_path: str | Path = DB_PATH) -> dict[str, Any]:
    rows = search_students([], db_path=db_path)
    grades = [r["average_grade"] for r in rows if r["average_grade"] > 0]
    return {
        "students": len(rows),
        "average_grade": round(sum(grades) / len(grades), 2) if grades else 0,
        "plan_completed": sum(r["plan_status"] == "Выполнено" for r in rows),
        "plan_not_completed": sum(r["plan_status"] == "Не выполнено" for r in rows),
    }
