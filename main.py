import json
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox as mb, simpledialog as sd, filedialog as fd
import hashlib
import shutil
import data_io
import analytics
import ui_config

from data_manager import DataManager, DATA, DB_PATH, password_hash, fio, hours

COLORS = {'Студент':ui_config.COLORS['student'],'Преподаватель':ui_config.COLORS['teacher'],'Деканат':ui_config.COLORS['dean'],'Администратор':ui_config.COLORS['admin']}





class ElectiveSystemGUI:
    def __init__(self,root):
        self.root=root; self.db=DataManager(); root.title('Система управления факультативами (Вариант №10)'); root.geometry('1050x650'); root.minsize(850,550)
        ttk.Style().configure('Treeview',rowheight=27,font=ui_config.font('body')); self.login()
    def clear(self):
        for w in self.root.winfo_children(): w.destroy()
    def button(self,parent,text,command,color=ui_config.COLORS['student'],**kw):
        b=tk.Button(parent,text=text,command=command,bg=color,fg='white',font=ui_config.font('button'),bd=0,padx=12,pady=8,**kw); return b
    def safe(self,fn):
        try: return fn()
        except Exception as exc: mb.showerror('Ошибка',str(exc))
    def login(self):
        self.clear(); self.root.configure(bg=ui_config.COLORS['header'])
        tk.Label(self.root,text='СИСТЕМА УПРАВЛЕНИЯ ФАКУЛЬТАТИВАМИ',bg=ui_config.COLORS['header'],fg='white',font=ui_config.font('title')).pack(pady=(90,20))
        tk.Label(self.root,text='Вариант №10 • Выберите роль',bg=ui_config.COLORS['header'],fg='white',font=ui_config.font('subtitle')).pack(pady=15)
        f=tk.Frame(self.root,bg=ui_config.COLORS['header']); f.pack()
        for i,(role,color) in enumerate(COLORS.items()): self.button(f,role.upper(),lambda r=role:self.auth(r),color,width=22).grid(row=i//2,column=i%2,padx=10,pady=8)
    def auth(self,role):
        self.clear(); self.root.configure(bg=ui_config.COLORS['background'])
        tk.Label(self.root,text='Вход: '+role,bg=ui_config.COLORS['background'],fg=COLORS[role],font=ui_config.font('title')).pack(pady=(70,30))
        accounts=[k for k,v in self.db.data['users'].items() if v['role']==role]
        tk.Label(self.root,text='Логин',bg=ui_config.COLORS['background']).pack(); login=ttk.Combobox(self.root,values=accounts,state='readonly',width=35); login.pack(pady=8)
        if accounts: login.current(0)
        tk.Label(self.root,text='Пароль',bg=ui_config.COLORS['background']).pack(); pwd=ttk.Entry(self.root,show='*',width=38); pwd.pack(pady=8)
        def enter():
            u=self.db.data['users'].get(login.get())
            if not u or u['role']!=role or u['password_hash']!=password_hash(pwd.get()): mb.showerror('Ошибка','Неверный логин или пароль'); return
            self.role=role; self.sid=u['person_id']; self.panel()
        self.button(self.root,'Войти',enter,COLORS[role],width=20).pack(pady=10); self.button(self.root,'Назад',self.login,ui_config.COLORS['muted'],width=20).pack()
        pwd.bind('<Return>',lambda e:enter())
    def panel(self):
        self.clear(); self.root.configure(bg=ui_config.COLORS['background']); color=COLORS[self.role]
        header=tk.Frame(self.root,bg=color); header.pack(fill='x')
        title=self.role.upper()
        if self.sid is not None: title+=' — '+fio(self.db.get('students' if self.role=='Студент' else 'teachers',self.sid))
        tk.Label(header,text=title,bg=color,fg='white',font=ui_config.font('section')).pack(side='left',padx=15,pady=16)
        self.button(header,'Выйти',self.login,ui_config.COLORS['header']).pack(side='right',padx=12,pady=8)
        self.tabs=ttk.Notebook(self.root); self.tabs.pack(fill='both',expand=True,padx=10,pady=10)
        if self.role=='Студент': specs=[('Каталог факультативов',self.catalog),('Мои факультативы',self.mine),('Мои оценки',self.grades),('Контроль объёма',self.volume)]
        elif self.role=='Преподаватель': specs=[('Мои факультативы',self.teacher_courses),('Создать факультатив',self.course_form),('Выставление оценок',self.grade_form)]
        elif self.role=='Деканат': specs=[('Студенты',lambda f:self.people(f,'student')),('Преподаватели',lambda f:self.people(f,'teacher')),('Факультативы',self.all_courses),('Отчёты',self.reports),('Аналитический поиск',self.analytics_search)]
        else: specs=[('Панель администратора',self.admin_panel),('Мониторинг',self.monitor),('Пользователи',self.users),('Аналитика',self.analytics_search)]
        self.builders={}
        for name,fn in specs:
            f=ttk.Frame(self.tabs); self.tabs.add(f,text=name); self.builders[str(f)]=fn
        self.tabs.bind('<<NotebookTabChanged>>',lambda e:self.refresh()); self.refresh()
    def refresh(self):
        tab=self.tabs.select()
        if not tab or tab not in self.builders:return
        f=self.root.nametowidget(tab)
        for w in f.winfo_children():w.destroy()
        self.builders[tab](f)
    def table(self,f,columns,rows):
        box=ttk.Frame(f); box.pack(fill='both',expand=True,padx=10,pady=10)
        t=ttk.Treeview(box,columns=columns,show='headings',selectmode='browse')
        for col in columns:t.heading(col,text=col); t.column(col,width=max(80,950//len(columns)),anchor='center')
        for row in rows:t.insert('','end',values=row)
        scroll=ttk.Scrollbar(box,orient='vertical',command=t.yview); t.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); t.pack(fill='both',expand=True)
        return t
    def selected(self,t):
        if not t.selection():raise ValueError('Выберите строку таблицы')
        return int(t.item(t.selection()[0],'values')[0])
    def bar(self,f): b=ttk.Frame(f); b.pack(fill='x',padx=10,pady=10); return b
    def action(self,b,text,fn,color=ui_config.COLORS['student']):self.button(b,text,lambda:self.safe(fn),color).pack(side='left',padx=4)
    def catalog(self,f):
        ids=self.db.get('students',self.sid)['electives']; rows=[]
        for e in self.db.data['electives'].values():
            if e['is_active']:rows.append((e['id'],e['name'],fio(self.db.get('teachers',e['teacher_id'])),hours(e),len(e['semesters']),f"{len(e['students'])}/{e['capacity']}",'Записан' if e['id'] in ids else 'Доступен'))
        t=self.table(f,('ID','Название','Преподаватель','Всего часов','Семестров','Записано','Статус'),rows)
        t.tag_configure('enrolled',background='#d5f5e3')
        for item in t.get_children():
            if t.item(item,'values')[-1]=='Записан':t.item(item,tags=('enrolled',))
        def enroll():self.db.enroll(self.sid,self.selected(t));self.refresh();mb.showinfo('Запись','Вы записаны на факультатив')
        def cancel():
            eid=self.selected(t)
            if mb.askyesno('Подтверждение','Отменить запись?'):self.db.cancel(self.sid,eid);self.refresh()
        b=self.bar(f);self.action(b,'Записаться на выбранный',enroll);self.action(b,'Отменить запись',cancel,ui_config.COLORS['danger']);self.action(b,'Обновить',self.refresh,ui_config.COLORS['muted'])
    def course_rows(self,courses):
        return [(e['id'],e['name'],s['semester_number'],s['year'],s['lectures'],s['practices'],s['labs'],hours(e)) for e in courses for s in e['semesters']]
    def mine(self,f):
        self.table(f,('ID','Факультатив','Семестр','Год','Лекции','Практики','Лаб. работы','Всего'),self.course_rows([self.db.get('electives',eid) for eid in self.db.get('students',self.sid)['electives']]))
    def grades(self,f):
        rows=[]
        for g in self.db.data['grades']:
            if g['student_id']==self.sid:rows.append((self.db.get('electives',g['elective_id'])['name'],g['semester'],g['grade'],g['date'],self.db.final_grade(self.sid,g['elective_id'])))
        t=self.table(f,('Факультатив','Семестр','Оценка','Дата','Итоговая оценка'),rows)
        for tag,color in [('good','#d5f5e3'),('mid','#fff2c6'),('bad','#f8d7da')]:t.tag_configure(tag,background=color)
        for item in t.get_children():
            g=int(t.item(item,'values')[2]);t.item(item,tags=('good' if g>=4 else 'mid' if g==3 else 'bad',))
        ttk.Label(f,text=f'Всего оценок: {len(rows)} | Средний балл: '+(f'{sum(r[2] for r in rows)/len(rows):.2f}' if rows else '—')).pack(pady=12)
    def volume(self,f):
        h=self.db.student_hours(self.sid); required=self.db.data['required_hours']
        ttk.Label(f,text='Контроль минимального объёма факультативов',font=ui_config.font('section_large')).pack(pady=40)
        ttk.Label(f,text=f'Часы по выбранным курсам: {h}     Требуется: {required}',font=ui_config.font('large_value')).pack(pady=25)
        ttk.Progressbar(f,maximum=required,value=min(h,required),length=500).pack(pady=20)
        ttk.Label(f,text='Требование выполнено по плану' if h>=required else f'Осталось набрать {required-h} ч.',font=ui_config.font('body')).pack()
        ttk.Label(f,text='Расчёт по запланированным часам выбранных курсов.').pack(pady=12)
    def own(self):return [e for e in self.db.data['electives'].values() if e['teacher_id']==self.sid]
    def teacher_courses(self,f):
        t=self.table(f,('ID','Название','Часы','Семестров','Студентов'),[(e['id'],e['name'],hours(e),len(e['semesters']),len(e['students'])) for e in self.own()])
        def students():
            e=self.db.get('electives',self.selected(t));w=tk.Toplevel(self.root);w.title('Студенты: '+e['name']);w.geometry('750x350');self.table(w,('ID','ФИО','Группа'),[(s,fio(self.db.get('students',s)),self.db.get('students',s)['group']) for s in e['students']])
        def edit():
            e=self.db.get('electives',self.selected(t));w=tk.Toplevel(self.root);w.title('Редактирование факультатива');w.geometry('750x550');self.course_form(w,e)
        b=self.bar(f);self.action(b,'Просмотреть студентов',students);self.action(b,'Редактировать',edit)
    def course_form(self,f,old=None):
        box=ttk.Frame(f);box.pack(pady=15)
        entries={}
        def field(label,value,row):
            ttk.Label(box,text=label).grid(row=row,column=0,sticky='w',padx=8,pady=4);v=ttk.Entry(box,width=38);v.insert(0,str(value));v.grid(row=row,column=1,padx=8,pady=4);return v
        for i,(key,label,val) in enumerate([('name','Название',''),('description','Описание',''),('min_hours','Минимум часов',30),('capacity','Количество мест',20)]):entries[key]=field(label,old[key] if old else val,i)
        count=field('Количество семестров',len(old['semesters']) if old else 1,4)
        ttk.Label(box,text='Для каждого семестра: лекции, практики, лабораторные, год').grid(row=5,column=0,columnspan=2,pady=8)
        semester=field('Семестры (через ;)', '; '.join(','.join(str(s[k]) for k in ('lectures','practices','labs','year')) for s in old['semesters']) if old else '16,16,8,2026',6)
        ttk.Label(box,text='Пример двух семестров: 16,16,8,2026; 16,8,8,2027').grid(row=7,column=0,columnspan=2,pady=6)
        def save():
            sem=[tuple(map(int,s.split(','))) for s in semester.get().split(';')]
            if len(sem)!=int(count.get()) or any(len(s)!=4 for s in sem):raise ValueError('Проверьте количество семестров и четыре значения в каждом')
            self.db.add_elective(self.sid,entries['name'].get(),entries['description'].get(),int(entries['min_hours'].get()),int(entries['capacity'].get()),sem,old['id'] if old else None)
            mb.showinfo('Сохранено','Факультатив сохранён')
            if old:f.destroy();self.refresh()
            else:self.tabs.select(0)
        self.button(box,'Сохранить факультатив',lambda:self.safe(save),ui_config.COLORS['success']).grid(row=8,column=0,columnspan=2,pady=15)
    def grade_form(self,f):
        top=self.bar(f);courses=self.own(); names=[f"{e['id']} — {e['name']}" for e in courses]; combo=ttk.Combobox(top,values=names,state='readonly',width=40);combo.pack(side='left',padx=8)
        if names:combo.current(0)
        ttk.Label(top,text='Семестр:').pack(side='left'); sem=ttk.Entry(top,width=6);sem.insert(0,'1');sem.pack(side='left',padx=8)
        body=ttk.Frame(f);body.pack(fill='both',expand=True)
        def load():
            for w in body.winfo_children():w.destroy()
            if not combo.get():return
            eid=int(combo.get().split(' — ')[0]);e=self.db.get('electives',eid);n=int(sem.get())
            if not 1<=n<=len(e['semesters']):raise ValueError('Нет такого семестра')
            t=self.table(body,('ID','ФИО','Группа','Текущая оценка','Новая оценка'),[(s,fio(self.db.get('students',s)),self.db.get('students',s)['group'],self.db.final_grade(s,eid),'') for s in e['students']])
            def edit(event=None):
                if not t.selection():return
                v=sd.askinteger('Оценка','Введите оценку от 1 до 5',minvalue=1,maxvalue=5,parent=self.root)
                if v is not None:t.set(t.selection()[0],'Новая оценка',v)
            def all_grades():
                v=sd.askinteger('Оценка','Оценка всем студентам',minvalue=1,maxvalue=5,parent=self.root)
                if v is not None:
                    for i in t.get_children():t.set(i,'Новая оценка',v)
            def save():
                for i in t.get_children():
                    row=t.item(i,'values')
                    if row[4]:self.db.set_grade(int(row[0]),eid,n,int(row[4]))
                load();mb.showinfo('Сохранено','Оценки сохранены')
            t.bind('<Double-1>',edit);b=self.bar(body);self.action(b,'Сохранить все оценки',save,ui_config.COLORS['success']);self.action(b,'Быстрая оценка всем',all_grades);self.action(b,'Изменить оценку',edit)
        self.action(top,'Загрузить студентов',load); self.safe(load)
    def people(self,f,kind):
        keys=['last_name','first_name','patronymic']+(['group','address','phone'] if kind=='student' else ['department'])
        labels=['Фамилия','Имя','Отчество']+(['Группа','Адрес','Телефон'] if kind=='student' else ['Кафедра'])
        self.table(f,tuple(['ID']+labels+['Факультативов']),[(p['id'],*(p[k] for k in keys),len(p['electives'])) for p in self.db.data[kind+'s'].values()])
        def add():
            w=tk.Toplevel(self.root);w.title('Добавление студента' if kind=='student' else 'Добавление преподавателя');w.geometry('470x400');w.transient(self.root);w.grab_set(); entries=[]
            for i,label in enumerate(labels):
                ttk.Label(w,text=label).grid(row=i,column=0,padx=12,pady=8);e=ttk.Entry(w,width=30);e.grid(row=i,column=1,padx=12,pady=8);entries.append(e)
            def save():self.db.add_person(kind,[e.get().strip() for e in entries]);w.destroy();self.refresh()
            self.button(w,'Сохранить',lambda:self.safe(save),ui_config.COLORS['dean']).grid(row=len(labels),column=0,columnspan=2,pady=15)
        b=self.bar(f);self.action(b,'Добавить студента' if kind=='student' else 'Добавить преподавателя',add,ui_config.COLORS['dean']);self.action(b,'Обновить',self.refresh,ui_config.COLORS['muted'])
    def all_courses(self,f):self.table(f,('ID','Название','Часы','Семестров','Записано'),[(e['id'],e['name'],hours(e),len(e['semesters']),len(e['students'])) for e in self.db.data['electives'].values()])
    def reports(self,f):
        nb=ttk.Notebook(f);nb.pack(fill='both',expand=True);a=ttk.Frame(nb);b=ttk.Frame(nb);c=ttk.Frame(nb)
        nb.add(a,text='По студентам');nb.add(b,text='По факультативам');nb.add(c,text='Успеваемость')
        rows=[]
        for s in self.db.data['students'].values():
            gs=[g['grade'] for g in self.db.data['grades'] if g['student_id']==s['id']]; h=self.db.student_hours(s['id']);rows.append((fio(s),s['group'],len(s['electives']),round(sum(gs)/len(gs),2) if gs else '—',h,'Выполнено по плану' if h>=self.db.data['required_hours'] else 'Не выполнено'))
        self.table(a,('ФИО','Группа','Курсов','Средний балл','Часы','Статус'),rows); self.all_courses(b)
        self.table(c,('Студент','Факультатив','Семестр','Оценка','Дата'),[(fio(self.db.get('students',g['student_id'])),self.db.get('electives',g['elective_id'])['name'],g['semester'],g['grade'],g['date']) for g in self.db.data['grades']]);ttk.Label(c,text='Распределение: '+', '.join(f'{n}: {sum(g["grade"]==n for g in self.db.data["grades"])}' for n in range(1,6))).pack(pady=8)
    def analytics_search(self,f):
        """Интерфейс произвольного аналитического поиска по данным SQLite."""
        ttk.Label(f,text='АНАЛИТИЧЕСКИЙ ПОИСК ПО БАЗЕ ДАННЫХ',font=ui_config.font('analytic_title')).pack(pady=(12,5))
        ttk.Label(f,text='Добавьте одно или несколько условий. Значения объединяются выбранной логической связкой.',foreground='#555').pack(pady=(0,8))
        top=ttk.Frame(f); top.pack(fill='x',padx=12)
        ttk.Label(top,text='Связка условий:').pack(side='left')
        join=ttk.Combobox(top,values=['AND','OR'],state='readonly',width=8); join.set('AND'); join.pack(side='left',padx=8)
        conditions=ttk.Frame(f); conditions.pack(fill='x',padx=12,pady=6)
        rows=[]
        field_names=list(analytics.FIELDS)
        operator_names=list(analytics.OPERATORS)
        def add_condition():
            line=ttk.Frame(conditions); line.pack(fill='x',pady=3)
            field=ttk.Combobox(line,values=field_names,state='readonly',width=31)
            field.set('Группа'); field.pack(side='left',padx=3)
            op=ttk.Combobox(line,values=operator_names,state='readonly',width=19)
            op.set('Равно'); op.pack(side='left',padx=3)
            value=ttk.Entry(line,width=28); value.pack(side='left',padx=3,fill='x',expand=True)
            def remove():
                rows[:] = [r for r in rows if r['line'] is not line]
                line.destroy()
            ttk.Button(line,text='Удалить',command=remove).pack(side='left',padx=3)
            rows.append({'line':line,'field':field,'operator':op,'value':value})
        add_condition()
        controls=ttk.Frame(f); controls.pack(fill='x',padx=12,pady=5)
        ttk.Button(controls,text='Добавить условие',command=add_condition).pack(side='left',padx=3)
        result_frame=ttk.Frame(f); result_frame.pack(fill='both',expand=True,padx=12,pady=8)
        columns=('id','fio','group','courses','hours','average','plan')
        tree=ttk.Treeview(result_frame,columns=columns,show='headings',height=12)
        headers={'id':'ID','fio':'ФИО','group':'Группа','courses':'Факультативов','hours':'Часы','average':'Средний балл','plan':'Минимум часов'}
        widths={'id':50,'fio':250,'group':100,'courses':100,'hours':80,'average':100,'plan':130}
        for col in columns:
            tree.heading(col,text=headers[col]); tree.column(col,width=widths[col],anchor='center')
        scroll=ttk.Scrollbar(result_frame,orient='vertical',command=tree.yview); tree.configure(yscrollcommand=scroll.set)
        tree.pack(side='left',fill='both',expand=True); scroll.pack(side='right',fill='y')
        status=ttk.Label(f,text='Добавьте условия поиска и нажмите «Найти»'); status.pack(anchor='w',padx=15,pady=(0,8))
        def run_search():
            criteria=[]
            for row in rows:
                criteria.append({'field':row['field'].get(),'operator':row['operator'].get(),'value':row['value'].get()})
            found=analytics.search_students(criteria,join.get(),DB_PATH)
            for item in tree.get_children(): tree.delete(item)
            for item in found:
                full_name=' '.join((item['last_name'],item['first_name'],item['patronymic'])).strip()
                tree.insert('','end',values=(item['id'],full_name,item['group_name'],item['course_count'],item['total_hours'],f"{item['average_grade']:.2f}",item['plan_status']))
            status.config(text=f'Найдено записей: {len(found)} | Источник: {DB_PATH.name}')
        def clear_search():
            for row in rows: row['line'].destroy()
            rows.clear(); add_condition()
            for item in tree.get_children(): tree.delete(item)
            status.config(text='Условия сброшены')
        ttk.Button(controls,text='Найти',command=lambda:self.safe(run_search)).pack(side='left',padx=3)
        ttk.Button(controls,text='Сбросить',command=clear_search).pack(side='left',padx=3)
        ttk.Label(f,text='Доступные поля: ФИО, группа, факультатив, преподаватель, число курсов, часы, средний балл, выполнение плана и активность.',wraplength=950).pack(anchor='w',padx=15,pady=(0,8))

    def admin_panel(self,f):
        ttk.Label(f,text='Администрирование системы',font=ui_config.font('title')).pack(pady=25)
        box=ttk.Frame(f);box.pack()
        def backup():
            path=DATA.with_name('backup_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json');shutil.copy2(DATA,path);mb.showinfo('Резервная копия',str(path))
        def restore():
            path=fd.askopenfilename(filetypes=[('JSON','*.json')])
            if not path:return
            d=json.loads(Path(path).read_text(encoding='utf-8'))
            if not isinstance(d,dict) or not set(self.db.data)<=set(d):raise ValueError('Неподходящий файл резервной копии')
            if mb.askyesno('Восстановление','Заменить текущие данные?'):
                self.db.data=d;self.db.save();self.login()
        def export_data():
            folder=fd.askdirectory(title='Выберите папку для экспорта')
            if not folder:return
            files=data_io.export_all(self.db.data,folder)
            mb.showinfo('Экспорт завершён','Созданы файлы:\n'+'\n'.join(Path(x).name for x in files))
        def import_json_data():
            path=fd.askopenfilename(title='Выберите JSON-файл',filetypes=[('JSON','*.json')])
            if not path:return
            if not mb.askyesno('Импорт JSON','Текущая база будет полностью заменена. Перед продолжением рекомендуется экспортировать резервную копию. Продолжить?'):return
            new_data=data_io.import_json(path)
            self.db.data=new_data;self.db.save();self.login()
            mb.showinfo('Импорт завершён','Данные успешно загружены из JSON.')
        def import_csv_data():
            kind=sd.askstring('Импорт CSV','Введите раздел: students, teachers, electives или grades',parent=self.root)
            if not kind:return
            kind=kind.strip().lower()
            functions={'students':data_io.import_students_csv,'teachers':data_io.import_teachers_csv,'electives':data_io.import_electives_csv,'grades':data_io.import_grades_csv}
            if kind not in functions:raise ValueError('Допустимые разделы: students, teachers, electives, grades')
            path=fd.askopenfilename(title='Выберите CSV-файл',filetypes=[('CSV','*.csv')])
            if not path:return
            new_data,stats=functions[kind](self.db.data,path)
            errors=data_io.validate_data(new_data)
            if errors:raise ValueError('После импорта обнаружены ошибки: '+'; '.join(errors))
            if stats['added']+stats['updated']>0:
                self.db.data=new_data;self.db.save();self.refresh()
            message='Добавлено: {added}\nОбновлено: {updated}\nПропущено: {skipped}'.format(**stats)
            if stats.get('errors'):message+='\n\nОшибки:\n'+'\n'.join(stats['errors'][:10])
            mb.showinfo('Результат импорта CSV',message)
        def settings():
            n=sd.askinteger('Настройки','Минимальный объём часов',initialvalue=self.db.data['required_hours'],minvalue=1,parent=self.root)
            if n:self.db.data['required_hours']=n;self.db.save();mb.showinfo('Настройки','Сохранено')
        actions=[
            ('Управление пользователями',lambda:self.tabs.select(2)),
            ('Аналитический поиск',lambda:self.tabs.select(3)),
            ('Мониторинг системы',lambda:self.tabs.select(1)),
            ('Резервное копирование',backup),
            ('Восстановление данных',restore),
            ('Экспорт данных (JSON/CSV/TXT)',export_data),
            ('Импорт данных (JSON)',import_json_data),
            ('Импорт данных (CSV)',import_csv_data),
            ('Настройки системы',settings),
        ]
        for i,(label,fn) in enumerate(actions):
            self.button(box,label,lambda a=fn:self.safe(a),ui_config.COLORS['header'],width=29).grid(row=i//2,column=i%2,padx=8,pady=8)
    def monitor(self,f):
        ttk.Label(f,text='СОСТОЯНИЕ СИСТЕМЫ',font=ui_config.font('section_large')).pack(pady=25)
        for label,value in [('Студентов',len(self.db.data['students'])),('Преподавателей',len(self.db.data['teachers'])),('Факультативов',len(self.db.data['electives'])),('Оценок',len(self.db.data['grades'])),('Файл данных',DATA.name),('Размер файла',str(DATA.stat().st_size)+' байт'),('Минимальный объём',self.db.data['required_hours']),('Следующие ID',str(self.db.data['next_ids']))]:ttk.Label(f,text=f'{label}: {value}',font=ui_config.font('section')).pack(pady=7)
        self.button(f,'Обновить',self.refresh).pack(pady=12)
    def users(self,f):
        t=self.table(f,('Логин','Роль','ID'),[(k,v['role'],v['person_id'] or '—') for k,v in self.db.data['users'].items()])
        def reset():
            if not t.selection():raise ValueError('Выберите пользователя')
            login=t.item(t.selection()[0],'values')[0];p=sd.askstring('Пароль','Новый пароль',show='*',parent=self.root)
            if p:self.db.data['users'][login]['password_hash']=password_hash(p);self.db.save();mb.showinfo('Сохранено','Пароль изменён')
        self.action(self.bar(f),'Изменить пароль',reset,ui_config.COLORS['danger'])

if __name__=='__main__':
    root=tk.Tk();ElectiveSystemGUI(root);root.mainloop()
