Рефакторинг проекта «Система управления факультативами»

Исходное состояние: архив СР5_Камилов_вариант_10.zip.

Изменение: логика управления данными вынесена из main.py в отдельный модуль data_manager.py.
В data_manager.py находятся DataManager, функции password_hash/fio/hours и пути к файлам данных.
main.py отвечает за графический интерфейс, хранит цветовую схему интерфейса и импортирует нужные объекты из data_manager.py.

Поведение приложения не менялось. Для совместимости тесты по-прежнему могут обращаться к main.DataManager.

Проверка после рефакторинга:
- test_analytics.py: 10/10;
- test_business_logic.py: 16/16;
- test_io.py: 11/11;
- всего: 37/37.

Запуск из папки проекта:
python -m unittest -v test_analytics.py
python -m unittest -v test_business_logic.py
python test_io.py

Либо запустить test_all.bat в Windows.
