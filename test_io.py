"""Ручные тесты модуля data_io.py. Запуск: python test_io.py"""
import tempfile
from pathlib import Path
import data_io


def sample_data():
    return {
        "students": {
            "1": {"id": 1, "last_name": "Сидоров", "first_name": "Петр", "patronymic": "Алексеевич", "group": "ИФ-21", "address": "ул. Ленина 10", "phone": "89001112233", "electives": [1], "is_active": True}
        },
        "teachers": {
            "1": {"id": 1, "last_name": "Иванов", "first_name": "Иван", "patronymic": "Иванович", "department": "Информатики", "electives": [1], "is_active": True}
        },
        "electives": {
            "1": {"id": 1, "name": "Python для анализа данных", "description": "Основы Python", "teacher_id": 1, "min_hours": 20, "capacity": 10, "students": [1], "is_active": True,
                  "semesters": [{"lectures": 10, "practices": 10, "labs": 5, "year": 2026, "semester_number": 1}]}
        },
        "grades": [{"student_id": 1, "elective_id": 1, "semester": 1, "grade": 5, "date": "2026-12-25"}],
        "users": {"student1": {"role": "Студент", "person_id": 1, "password_hash": "abc"},
                  "teacher1": {"role": "Преподаватель", "person_id": 1, "password_hash": "abc"},
                  "admin": {"role": "Администратор", "person_id": None, "password_hash": "abc"}},
        "next_ids": {"student": 2, "teacher": 2, "elective": 2}, "required_hours": 60
    }


def main():
    checks = []
    def check(name, fn):
        try:
            fn(); checks.append((name, True, "успешно"))
        except Exception as exc:
            checks.append((name, False, str(exc)))

    data = sample_data()
    folder = Path(tempfile.mkdtemp(prefix="sr4_manual_tests_"))
    check("1. Проверка структуры исходных данных", lambda: (_ for _ in ()).throw(AssertionError(data_io.validate_data(data))) if data_io.validate_data(data) else None)
    check("2. Экспорт полной базы в JSON", lambda: data_io.export_json(data, folder / "backup.json"))
    check("3. Импорт JSON и сравнение данных", lambda: (_ for _ in ()).throw(AssertionError("данные отличаются")) if data_io.import_json(folder / "backup.json") != data else None)
    check("4. Экспорт и импорт студентов CSV", lambda: (_ for _ in ()).throw(AssertionError("ошибка импорта")) if data_io.import_students_csv(data, data_io.export_students_csv(data, folder / "students.csv")) [1]["skipped"] else None)
    check("5. Экспорт и импорт преподавателей CSV", lambda: (_ for _ in ()).throw(AssertionError("ошибка импорта")) if data_io.import_teachers_csv(data, data_io.export_teachers_csv(data, folder / "teachers.csv")) [1]["skipped"] else None)
    check("6. Экспорт и импорт факультативов CSV", lambda: (_ for _ in ()).throw(AssertionError("ошибка импорта")) if data_io.import_electives_csv(data, data_io.export_electives_csv(data, folder / "electives.csv")) [1]["skipped"] else None)
    check("7. Экспорт и импорт оценок CSV", lambda: (_ for _ in ()).throw(AssertionError("ошибка импорта")) if data_io.import_grades_csv(data, data_io.export_grades_csv(data, folder / "grades.csv")) [1]["skipped"] else None)
    check("8. Формирование текстового отчёта TXT", lambda: data_io.export_report_txt(data, folder / "report.txt"))
    check("9. Комплексный экспорт всех форматов", lambda: (_ for _ in ()).throw(AssertionError("не все файлы созданы")) if len(data_io.export_all(data, folder / "all")) != 6 else None)
    def bad_json():
        (folder / "bad.json").write_text("{broken", encoding="utf-8")
        try: data_io.import_json(folder / "bad.json")
        except ValueError: return
        raise AssertionError("повреждённый JSON принят")
    check("10. Отказ при импорте повреждённого JSON", bad_json)
    def bad_csv():
        (folder / "bad_students.csv").write_text("id,last_name,first_name,patronymic,group,address,phone,electives\n2,Иванов,Иван,Иванович,ИФ-22,ул. Мира,abc,1\n", encoding="utf-8")
        _, stats = data_io.import_students_csv(data, folder / "bad_students.csv")
        if stats["skipped"] != 1: raise AssertionError(f"ожидался пропуск строки: {stats}")
    check("11. Пропуск некорректной строки CSV", bad_csv)

    print("РЕЗУЛЬТАТЫ РУЧНОГО ТЕСТИРОВАНИЯ data_io.py")
    print("-" * 62)
    for name, ok, message in checks:
        print(("[OK] " if ok else "[FAIL] ") + name + " — " + message)
    passed = sum(1 for _, ok, _ in checks if ok)
    print("-" * 62)
    print(f"ИТОГО: {passed}/{len(checks)} тестов пройдено; ошибок: {len(checks)-passed}")
    if passed != len(checks): raise SystemExit(1)

if __name__ == "__main__":
    main()
