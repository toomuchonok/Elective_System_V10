"""Управление данными и бизнес-операциями системы факультативов."""

import json
import hashlib
from datetime import date
from pathlib import Path

import create_database

DATA = Path(__file__).with_name('elective_system_data.json')
DB_PATH = Path(__file__).with_name('elective_system.db')

def password_hash(password):
    return hashlib.sha256(password.encode()).hexdigest()
def fio(person):
    return ' '.join(person[k] for k in ('last_name','first_name','patronymic'))
def hours(course):
    return sum(s[k] for s in course['semesters'] for k in ('lectures','practices','labs'))
class DataManager:
    def __init__(self):
        if DATA.exists():
            self.load()
        else:
            self.data = {'students':{}, 'teachers':{}, 'electives':{}, 'grades':[], 'users':{},
                         'next_ids':{'student':1,'teacher':1,'elective':1}, 'required_hours':60}
            self.add_person('student', ['Сидоров','Петр','Алексеевич','ИФ-21','ул. Ленина 10','89001112233'])
            self.add_person('student', ['Козлова','Анна','Дмитриевна','ИФ-21','ул. Мира 15','89002223344'])
            self.add_person('student', ['Смирнов','Олег','Павлович','ИФ-22','ул. Мира 20','89003334455'])
            self.add_person('teacher', ['Иванов','Иван','Иванович','Информатики'])
            self.add_person('teacher', ['Петрова','Мария','Сергеевна','Математики'])
            for login,role in [('dean','Деканат'),('admin','Администратор')]:
                self.data['users'][login]={'role':role,'person_id':None,'password_hash':password_hash('1234')}
            self.add_elective(1,'Python для анализа данных','Основы Python',30,20,[(16,16,8,2026),(16,16,8,2027)])
            self.add_elective(1,'Машинное обучение','Основы классификации',30,20,[(16,16,8,2026)])
            self.add_elective(2,'Математическая статистика','Методы статистики',20,20,[(10,10,5,2026)])
            for sid,eid in [(1,3),(2,1),(2,2),(3,2)]: self.enroll(sid,eid)
            self.set_grade(2,1,1,5); self.set_grade(3,2,1,4); self.set_grade(1,3,1,4)
            self.save()
        create_database.sync_database(self.data, DB_PATH)
    def load(self):
        self.data=json.loads(DATA.read_text(encoding='utf-8'))
    def save(self):
        temp=DATA.with_suffix('.tmp')
        temp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding='utf-8')
        temp.replace(DATA)
        create_database.sync_database(self.data, DB_PATH)
    def new_id(self,kind):
        n=self.data['next_ids'][kind]; self.data['next_ids'][kind]+=1; return n
    def get(self,kind,n): return self.data[kind][str(n)]
    def add_person(self,kind,values):
        if not all(v.strip() for v in values): raise ValueError('Заполните все поля')
        if kind=='student' and not values[-1].isdigit(): raise ValueError('Телефон должен содержать цифры')
        n=self.new_id(kind)
        keys=['last_name','first_name','patronymic']+(['group','address','phone'] if kind=='student' else ['department'])
        p=dict(zip(keys,values),id=n,electives=[],is_active=True)
        self.data[kind+'s'][str(n)]=p
        self.data['users'][kind+str(n)]={'role':'Студент' if kind=='student' else 'Преподаватель','person_id':n,'password_hash':password_hash('1234')}
        self.save(); return n
    def add_elective(self,tid,name,description,min_hours,capacity,semesters,eid=None):
        if not name.strip() or min_hours<=0 or capacity<=0 or not semesters: raise ValueError('Укажите название, положительный минимум часов и число мест')
        if any(min(s[:3])<0 or sum(s[:3])<=0 or not 1900<=s[3]<=2100 for s in semesters): raise ValueError('Проверьте часы и год')
        if sum(sum(s[:3]) for s in semesters)<min_hours: raise ValueError('Объём курса меньше минимального')
        if eid is None:
            eid=self.new_id('elective'); students=[]; self.get('teachers',tid)['electives'].append(eid)
        else:
            old=self.get('electives',eid); students=old['students']
            if old['teacher_id']!=tid or capacity<len(students): raise ValueError('Недопустимое изменение курса')
            if any(g['elective_id']==eid and g['semester']>len(semesters) for g in self.data['grades']): raise ValueError('Нельзя удалить семестр с оценками')
        self.data['electives'][str(eid)]={'id':eid,'name':name,'description':description,'teacher_id':tid,'min_hours':min_hours,'capacity':capacity,'students':students,'is_active':True,
            'semesters':[dict(zip(('lectures','practices','labs','year'),s),semester_number=i) for i,s in enumerate(semesters,1)]}
        self.save()
    def enroll(self,sid,eid):
        s=self.get('students',sid); e=self.get('electives',eid)
        if eid in s['electives']: raise ValueError('Вы уже записаны на этот факультатив')
        if not e['is_active'] or len(e['students'])>=e['capacity']: raise ValueError('Нет свободных мест или курс закрыт')
        s['electives'].append(eid); e['students'].append(sid); self.save()
    def cancel(self,sid,eid):
        s=self.get('students',sid); e=self.get('electives',eid)
        if eid not in s['electives']: raise ValueError('Вы не записаны на курс')
        if any(g['student_id']==sid and g['elective_id']==eid for g in self.data['grades']): raise ValueError('Нельзя отменить запись при наличии оценок')
        s['electives'].remove(eid); e['students'].remove(sid); self.save()
    def set_grade(self,sid,eid,semester,grade):
        e=self.get('electives',eid)
        if sid not in e['students'] or not 1<=semester<=len(e['semesters']) or not 1<=grade<=5: raise ValueError('Некорректная оценка или семестр')
        self.data['grades'].append({'student_id':sid,'elective_id':eid,'semester':semester,'grade':grade,'date':date.today().isoformat()}); self.save()
    def final_grade(self,sid,eid):
        grades=[g for g in self.data['grades'] if g['student_id']==sid and g['elective_id']==eid]
        return grades[-1]['grade'] if grades else 'Нет'
    def student_hours(self,sid):
        return sum(hours(self.get('electives',eid)) for eid in self.get('students',sid)['electives'])
