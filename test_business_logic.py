
import unittest
import main


class BusinessLogicTests(unittest.TestCase):

    def setUp(self):
        # Создаём менеджер без запуска графического интерфейса
        self.db = main.DataManager.__new__(main.DataManager)

        self.db.data = {
            'students': {
                '1': {
                    'id': 1, 'last_name': 'Сидоров',
                    'first_name': 'Петр', 'patronymic': 'Алексеевич',
                    'group': 'ИФ-21', 'address': 'ул. Ленина',
                    'phone': '89001112233',
                    'electives': [], 'is_active': True
                },
                '2': {
                    'id': 2, 'last_name': 'Козлова',
                    'first_name': 'Анна', 'patronymic': 'Дмитриевна',
                    'group': 'ИФ-21', 'address': 'ул. Мира',
                    'phone': '89002223344',
                    'electives': [], 'is_active': True
                }
            },
            'teachers': {
                '1': {
                    'id': 1, 'last_name': 'Иванов',
                    'first_name': 'Иван', 'patronymic': 'Иванович',
                    'department': 'Информатики',
                    'electives': [], 'is_active': True
                }
            },
            'electives': {
                '1': {
                    'id': 1,
                    'name': 'Python',
                    'description': 'Основы Python',
                    'teacher_id': 1,
                    'min_hours': 20,
                    'capacity': 2,
                    'students': [],
                    'is_active': True,
                    'semesters': [{
                        'semester_number': 1,
                        'lectures': 10,
                        'practices': 10,
                        'labs': 5,
                        'year': 2026
                    }]
                }
            },
            'grades': [],
            'users': {},
            'next_ids': {
                'student': 3,
                'teacher': 2,
                'elective': 2
            },
            'required_hours': 60
        }

        # Не изменяем настоящие файлы проекта
        self.db.save = lambda: None

    def test_add_student(self):
        self.db.add_person(
            'student',
            ['Петров', 'Иван', 'Иванович',
             'ИФ-22', 'ул. Мира', '89005556677']
        )
        self.assertIn('3', self.db.data['students'])

    def test_add_teacher(self):
        self.db.add_person(
            'teacher',
            ['Смирнова', 'Анна', 'Игоревна', 'Физики']
        )
        self.assertIn('2', self.db.data['teachers'])

    def test_empty_person_fields(self):
        with self.assertRaises(ValueError):
            self.db.add_person(
                'student',
                ['', 'Иван', 'Иванович', 'ИФ-21', 'ул. Мира', '89001112233']
            )

    def test_invalid_phone(self):
        with self.assertRaises(ValueError):
            self.db.add_person(
                'student',
                ['Петров', 'Иван', 'Иванович',
                 'ИФ-21', 'ул. Мира', 'abc']
            )

    def test_successful_enrollment(self):
        self.db.enroll(1, 1)
        self.assertIn(1, self.db.data['students']['1']['electives'])
        self.assertIn(1, self.db.data['electives']['1']['students'])

    def test_duplicate_enrollment(self):
        self.db.enroll(1, 1)
        with self.assertRaises(ValueError):
            self.db.enroll(1, 1)

    def test_cancel_enrollment(self):
        self.db.enroll(1, 1)
        self.db.cancel(1, 1)
        self.assertNotIn(1, self.db.data['students']['1']['electives'])

    def test_cancel_with_grade(self):
        self.db.enroll(1, 1)
        self.db.set_grade(1, 1, 1, 5)
        with self.assertRaises(ValueError):
            self.db.cancel(1, 1)

    def test_set_grade(self):
        self.db.enroll(1, 1)
        self.db.set_grade(1, 1, 1, 5)
        self.assertEqual(self.db.final_grade(1, 1), 5)

    def test_invalid_grade(self):
        self.db.enroll(1, 1)
        with self.assertRaises(ValueError):
            self.db.set_grade(1, 1, 1, 6)

    def test_invalid_semester(self):
        self.db.enroll(1, 1)
        with self.assertRaises(ValueError):
            self.db.set_grade(1, 1, 2, 5)

    def test_course_capacity(self):
        self.db.data['electives']['1']['capacity'] = 1
        self.db.enroll(1, 1)
        with self.assertRaises(ValueError):
            self.db.enroll(2, 1)

    def test_inactive_course(self):
        self.db.data['electives']['1']['is_active'] = False
        with self.assertRaises(ValueError):
            self.db.enroll(1, 1)

    def test_student_hours(self):
        self.db.enroll(1, 1)
        self.assertEqual(self.db.student_hours(1), 25)

    def test_insufficient_course_hours(self):
        with self.assertRaises(ValueError):
            self.db.add_elective(
                1, 'Новый курс', 'Описание',
                30, 10, [(5, 5, 5, 2026)]
            )

    def test_course_capacity_edit(self):
        self.db.data['electives']['1']['students'] = [1, 2]
        with self.assertRaises(ValueError):
            self.db.add_elective(
                1, 'Python', 'Описание',
                20, 1, [(10, 10, 5, 2026)], eid=1
            )


if __name__ == '__main__':
    unittest.main(verbosity=2)
