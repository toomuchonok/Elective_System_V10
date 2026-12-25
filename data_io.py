"""Импорт и экспорт данных системы управления факультативами (вариант 10)."""
import csv
import copy
import json
import hashlib
from datetime import datetime
from pathlib import Path

APP_NAME = "Система управления факультативами"
VERSION = "1.0"
REQUIRED_KEYS = {"students", "teachers", "electives", "grades", "users", "next_ids", "required_hours"}


def validate_data(data):
    """Проверяет структуру и основные связи. Возвращает список ошибок."""
    errors = []
    if not isinstance(data, dict):
        return ["Корень файла должен быть JSON-объектом"]
    missing = REQUIRED_KEYS - set(data)
    if missing:
        return ["Отсутствуют разделы: " + ", ".join(sorted(missing))]
    for key in ("students", "teachers", "electives", "users"):
        if not isinstance(data[key], dict):
            errors.append(f"Раздел {key} должен быть объектом")
    if not isinstance(data["grades"], list):
        errors.append("Раздел grades должен быть списком")
    if not isinstance(data["next_ids"], dict):
        errors.append("Раздел next_ids должен быть объектом")
    if not isinstance(data["required_hours"], int) or data["required_hours"] <= 0:
        errors.append("required_hours должен быть положительным целым числом")
    if errors:
        return errors

    for sid, student in data["students"].items():
        if not isinstance(student, dict):
            errors.append(f"Студент {sid}: запись должна быть объектом")
            continue
        for field in ("last_name", "first_name", "patronymic", "group", "address", "phone", "electives"):
            if field not in student:
                errors.append(f"Студент {sid}: отсутствует поле {field}")
        if not isinstance(student.get("electives", []), list):
            errors.append(f"Студент {sid}: electives должен быть списком")
        for eid in student.get("electives", []):
            if str(eid) not in data["electives"]:
                errors.append(f"Студент {sid}: факультатив {eid} не существует")

    for tid, teacher in data["teachers"].items():
        if not isinstance(teacher, dict):
            errors.append(f"Преподаватель {tid}: запись должна быть объектом")
            continue
        for field in ("last_name", "first_name", "patronymic", "department", "electives"):
            if field not in teacher:
                errors.append(f"Преподаватель {tid}: отсутствует поле {field}")

    for eid, elective in data["electives"].items():
        if not isinstance(elective, dict):
            errors.append(f"Факультатив {eid}: запись должна быть объектом")
            continue
        for field in ("name", "teacher_id", "min_hours", "capacity", "students", "semesters"):
            if field not in elective:
                errors.append(f"Факультатив {eid}: отсутствует поле {field}")
        if str(elective.get("teacher_id")) not in data["teachers"]:
            errors.append(f"Факультатив {eid}: преподаватель не существует")
        if not isinstance(elective.get("semesters", []), list) or not elective.get("semesters"):
            errors.append(f"Факультатив {eid}: некорректный список семестров")
        for sid in elective.get("students", []):
            if str(sid) not in data["students"]:
                errors.append(f"Факультатив {eid}: студент {sid} не существует")

    for i, grade in enumerate(data["grades"], 1):
        if not isinstance(grade, dict):
            errors.append(f"Оценка {i}: запись должна быть объектом")
            continue
        for field in ("student_id", "elective_id", "semester", "grade", "date"):
            if field not in grade:
                errors.append(f"Оценка {i}: отсутствует поле {field}")
        if str(grade.get("student_id")) not in data["students"]:
            errors.append(f"Оценка {i}: студент не существует")
        if str(grade.get("elective_id")) not in data["electives"]:
            errors.append(f"Оценка {i}: факультатив не существует")
        if not isinstance(grade.get("grade"), int) or grade.get("grade") not in range(1, 6):
            errors.append(f"Оценка {i}: значение должно быть целым числом от 1 до 5")
    return errors


def _atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(content, encoding="utf-8", newline="")
    temp.replace(path)
    return str(path)


def export_json(data, path):
    errors = validate_data(data)
    if errors:
        raise ValueError("Экспорт отменён: " + "; ".join(errors))
    payload = {"app": APP_NAME, "version": VERSION,
               "exported_at": datetime.now().isoformat(timespec="seconds"), "data": data}
    return _atomic_write(path, json.dumps(payload, ensure_ascii=False, indent=2))


def import_json(path):
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Не удалось прочитать JSON: {exc}") from exc
    data = payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
    errors = validate_data(data)
    if errors:
        raise ValueError("Некорректные данные: " + "; ".join(errors))
    return copy.deepcopy(data)


def _write_csv(path, fields, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return str(path)


def _read_csv(path):
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ValueError(f"Не удалось прочитать CSV: {exc}") from exc


def export_students_csv(data, path):
    fields = ["id", "last_name", "first_name", "patronymic", "group", "address", "phone", "electives", "is_active"]
    rows = []
    for key, p in data["students"].items():
        rows.append({**p, "id": key, "electives": ";".join(map(str, p.get("electives", [])))})
    return _write_csv(path, fields, rows)


def import_students_csv(data, path):
    result = copy.deepcopy(data); added = updated = skipped = 0; errors = []
    for line, row in enumerate(_read_csv(path), 2):
        try:
            sid = int(row["id"]); required = [row.get(k, "").strip() for k in ("last_name", "first_name", "patronymic", "group", "address", "phone")]
            if sid <= 0 or not all(required) or not required[-1].isdigit(): raise ValueError("проверьте ID и обязательные поля")
            elective_ids = [int(x) for x in row.get("electives", "").split(";") if x.strip()]
            if any(str(eid) not in result["electives"] for eid in elective_ids): raise ValueError("указан несуществующий факультатив")
            p = dict(zip(("last_name", "first_name", "patronymic", "group", "address", "phone"), required))
            p.update(id=sid, electives=elective_ids, is_active=row.get("is_active", "True").lower() not in ("false", "0", "нет"))
            if str(sid) in result["students"]: updated += 1
            else: added += 1
            result["students"][str(sid)] = p
            result["users"].setdefault("student" + str(sid), {"role": "Студент", "person_id": sid, "password_hash": hashlib.sha256("1234".encode()).hexdigest()})
            for elective in result["electives"].values():
                elective["students"] = [x for x in elective.get("students", []) if x != sid]
            for eid in elective_ids:
                if sid not in result["electives"][str(eid)]["students"]:
                    result["electives"][str(eid)]["students"].append(sid)
            result["next_ids"]["student"] = max(result["next_ids"]["student"], sid + 1)
        except (ValueError, KeyError) as exc:
            skipped += 1; errors.append(f"Строка {line}: {exc}")
    return result, {"added": added, "updated": updated, "skipped": skipped, "errors": errors}


def export_teachers_csv(data, path):
    fields = ["id", "last_name", "first_name", "patronymic", "department", "electives", "is_active"]
    rows = [{**p, "id": key, "electives": ";".join(map(str, p.get("electives", [])))} for key, p in data["teachers"].items()]
    return _write_csv(path, fields, rows)


def import_teachers_csv(data, path):
    result = copy.deepcopy(data); added = updated = skipped = 0; errors = []
    for line, row in enumerate(_read_csv(path), 2):
        try:
            tid = int(row["id"]); values = [row.get(k, "").strip() for k in ("last_name", "first_name", "patronymic", "department")]
            if tid <= 0 or not all(values): raise ValueError("проверьте ID и обязательные поля")
            ids = [int(x) for x in row.get("electives", "").split(";") if x.strip()]
            if any(str(eid) not in result["electives"] for eid in ids): raise ValueError("указан несуществующий факультатив")
            p = dict(zip(("last_name", "first_name", "patronymic", "department"), values)); p.update(id=tid, electives=ids, is_active=True)
            if str(tid) in result["teachers"]: updated += 1
            else: added += 1
            result["teachers"][str(tid)] = p
            result["users"].setdefault("teacher" + str(tid), {"role": "Преподаватель", "person_id": tid, "password_hash": hashlib.sha256("1234".encode()).hexdigest()})
            result["next_ids"]["teacher"] = max(result["next_ids"]["teacher"], tid + 1)
        except (ValueError, KeyError) as exc:
            skipped += 1; errors.append(f"Строка {line}: {exc}")
    return result, {"added": added, "updated": updated, "skipped": skipped, "errors": errors}


def export_electives_csv(data, path):
    fields = ["id", "name", "description", "teacher_id", "min_hours", "capacity", "students", "is_active", "semesters"]
    rows = []
    for key, e in data["electives"].items():
        row = dict(e); row["id"] = key; row["students"] = ";".join(map(str, e.get("students", []))); row["semesters"] = json.dumps(e.get("semesters", []), ensure_ascii=False)
        rows.append(row)
    return _write_csv(path, fields, rows)


def import_electives_csv(data, path):
    result = copy.deepcopy(data); added = updated = skipped = 0; errors = []
    for line, row in enumerate(_read_csv(path), 2):
        try:
            eid = int(row["id"]); tid = int(row["teacher_id"]); minimum = int(row["min_hours"]); capacity = int(row["capacity"])
            if eid <= 0 or str(tid) not in result["teachers"] or not row.get("name", "").strip() or minimum <= 0 or capacity <= 0: raise ValueError("проверьте ID, преподавателя, название и числовые поля")
            students = [int(x) for x in row.get("students", "").split(";") if x.strip()]
            if len(students) > capacity or any(str(sid) not in result["students"] for sid in students): raise ValueError("некорректный список студентов")
            semesters = json.loads(row["semesters"])
            if not isinstance(semesters, list) or not semesters: raise ValueError("нет данных семестров")
            for sem in semesters:
                if any(k not in sem for k in ("lectures", "practices", "labs", "year")): raise ValueError("неверная структура семестра")
                if min(int(sem[k]) for k in ("lectures", "practices", "labs")) < 0: raise ValueError("отрицательное количество часов")
            e = {"id": eid, "name": row["name"].strip(), "description": row.get("description", ""), "teacher_id": tid,
                 "min_hours": minimum, "capacity": capacity, "students": students,
                 "is_active": row.get("is_active", "True").lower() not in ("false", "0", "нет"), "semesters": semesters}
            if str(eid) in result["electives"]:
                updated += 1
                old_teacher = result["electives"][str(eid)].get("teacher_id")
                if str(old_teacher) in result["teachers"]:
                    result["teachers"][str(old_teacher)]["electives"] = [x for x in result["teachers"][str(old_teacher)].get("electives", []) if x != eid]
            else: added += 1
            result["electives"][str(eid)] = e
            if eid not in result["teachers"][str(tid)].setdefault("electives", []):
                result["teachers"][str(tid)]["electives"].append(eid)
            for student in result["students"].values():
                student["electives"] = [x for x in student.get("electives", []) if x != eid]
            for sid in students:
                if eid not in result["students"][str(sid)]["electives"]:
                    result["students"][str(sid)]["electives"].append(eid)
            result["next_ids"]["elective"] = max(result["next_ids"]["elective"], eid + 1)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            skipped += 1; errors.append(f"Строка {line}: {exc}")
    return result, {"added": added, "updated": updated, "skipped": skipped, "errors": errors}


def export_grades_csv(data, path):
    fields = ["student_id", "elective_id", "semester", "grade", "date"]
    return _write_csv(path, fields, data["grades"])


def import_grades_csv(data, path):
    result = copy.deepcopy(data); added = skipped = 0; errors = []
    known = {(g["student_id"], g["elective_id"], g["semester"], g["grade"], g["date"]) for g in result["grades"]}
    for line, row in enumerate(_read_csv(path), 2):
        try:
            sid = int(row["student_id"]); eid = int(row["elective_id"]); sem = int(row["semester"]); grade = int(row["grade"]); dt = row["date"].strip()
            if str(sid) not in result["students"] or str(eid) not in result["electives"]: raise ValueError("студент или факультатив не существует")
            if grade not in range(1, 6) or sem < 1: raise ValueError("оценка должна быть 1–5, семестр — положительным")
            datetime.strptime(dt, "%Y-%m-%d")
            item = {"student_id": sid, "elective_id": eid, "semester": sem, "grade": grade, "date": dt}
            key = (sid, eid, sem, grade, dt)
            if key not in known: result["grades"].append(item); known.add(key); added += 1
        except (ValueError, KeyError) as exc:
            skipped += 1; errors.append(f"Строка {line}: {exc}")
    return result, {"added": added, "updated": 0, "skipped": skipped, "errors": errors}


def export_report_txt(data, path):
    lines = ["ОТЧЁТ ПО СИСТЕМЕ УПРАВЛЕНИЯ ФАКУЛЬТАТИВАМИ", "=" * 48,
             f"Дата формирования: {datetime.now():%d.%m.%Y %H:%M}", "",
             f"Студентов: {len(data['students'])}", f"Преподавателей: {len(data['teachers'])}",
             f"Факультативов: {len(data['electives'])}", f"Оценок: {len(data['grades'])}",
             f"Минимальный объём часов: {data['required_hours']}", "", "ФАКУЛЬТАТИВЫ", "-" * 48]
    for e in data["electives"].values():
        lines.append(f"{e['id']}. {e['name']} | студентов: {len(e['students'])}/{e['capacity']}")
    return _atomic_write(path, "\n".join(lines) + "\n")


def export_all(data, directory):
    folder = Path(directory); folder.mkdir(parents=True, exist_ok=True)
    files = [export_json(data, folder / "backup_system.json"),
             export_students_csv(data, folder / "students.csv"),
             export_teachers_csv(data, folder / "teachers.csv"),
             export_electives_csv(data, folder / "electives.csv"),
             export_grades_csv(data, folder / "grades.csv"),
             export_report_txt(data, folder / "report.txt")]
    return files
