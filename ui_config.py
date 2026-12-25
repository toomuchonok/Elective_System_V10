"""Единая точка хранения параметров оформления интерфейса.

Переключение тем и пользовательская настройка шрифтов в СР5 не реализуются.
Модуль отделяет параметры представления от бизнес-логики и упрощает
последующее добавление таких настроек.
"""
COLORS = {
    "background": "#ecf0f1",
    "header": "#2c3e50",
    "text": "#2c3e50",
    "student": "#3498db",
    "teacher": "#27ae60",
    "dean": "#e67e22",
    "admin": "#c0392b",
    "muted": "#95a5a6",
    "success": "#27ae60",
    "danger": "#c0392b",
}
FONTS = {
    "family": "Arial",
    "body": ("Arial", 10),
    "button": ("Arial", 11, "bold"),
    "section": ("Arial", 15, "bold"),
    "title": ("Arial", 20, "bold"),
    "subtitle": ("Arial", 13),
    "section_large": ("Arial", 18, "bold"),
    "large_value": ("Arial", 20),
    "analytic_title": ("Arial", 16, "bold"),
}

def font(name="body"):
    """Возвращает набор параметров шрифта по логическому имени."""
    return FONTS.get(name, FONTS["body"])
