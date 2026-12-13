"""Бизнес-логика: проверка введенных данных и подсчет статистики."""
import sqlite3
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional

import db

MAX_CATEGORY_LEN = 30
MAX_DESCRIPTION_LEN = 100
MAX_AMOUNT = Decimal("1000000000")  # миллиард - защита от опечаток
DATE_FORMAT = "%Y-%m-%d"


def parse_amount(text: str) -> int:
    """Превращает строку вида '150', '99.90' или '99,9' в копейки."""
    cleaned = text.strip().replace(" ", "").replace(",", ".")
    if not cleaned:
        raise ValueError("Сумма не может быть пустой")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError("Сумма должна быть числом, например 150 или 99.90")
    if not value.is_finite():
        raise ValueError("Сумма должна быть числом, например 150 или 99.90")
    if value <= 0:
        raise ValueError("Сумма должна быть больше нуля")
    if value > MAX_AMOUNT:
        raise ValueError("Слишком большая сумма")
    if value != value.quantize(Decimal("0.01")):
        raise ValueError("Не больше двух знаков после запятой")
    return int((value * 100).to_integral_value())


def format_amount(cents: int) -> str:
    """Форматирует копейки в строку: 123450 -> '1 234.50'."""
    rubles, kopecks = divmod(cents, 100)
    return "{:,}".format(rubles).replace(",", " ") + ".{:02d}".format(kopecks)


def parse_date(text: str, today: Optional[date] = None) -> str:
    """Проверяет дату в формате ГГГГ-ММ-ДД. Пустая строка - сегодня."""
    if today is None:
        today = date.today()
    text = text.strip()
    if not text:
        return today.strftime(DATE_FORMAT)
    try:
        parsed = datetime.strptime(text, DATE_FORMAT).date()
    except ValueError:
        raise ValueError("Дата должна быть в формате ГГГГ-ММ-ДД, например 2026-03-15")
    if parsed > today:
        raise ValueError("Дата не может быть в будущем")
    return parsed.strftime(DATE_FORMAT)


def normalize_category(text: str) -> str:
    """'  еДА ' -> 'Еда', чтобы одинаковые категории считались вместе."""
    cleaned = " ".join(text.split())
    if not cleaned:
        raise ValueError("Категория не может быть пустой")
    if len(cleaned) > MAX_CATEGORY_LEN:
        raise ValueError("Категория длиннее {} символов".format(MAX_CATEGORY_LEN))
    return cleaned.capitalize()


def normalize_description(text: str) -> str:
    """Описание необязательное, но не длиннее MAX_DESCRIPTION_LEN."""
    cleaned = " ".join(text.split())
    if len(cleaned) > MAX_DESCRIPTION_LEN:
        raise ValueError("Описание длиннее {} символов".format(MAX_DESCRIPTION_LEN))
    return cleaned


def parse_id(text: str) -> int:
    """Проверяет номер записи."""
    try:
        value = int(text.strip())
    except ValueError:
        raise ValueError("Номер записи должен быть целым числом")
    if value <= 0:
        raise ValueError("Номер записи должен быть положительным")
    return value


def add_expense(conn: sqlite3.Connection, amount_text: str, category_text: str,
                description_text: str = "", date_text: str = "",
                today: Optional[date] = None) -> int:
    """Проверяет данные и сохраняет расход. Возвращает id новой записи."""
    amount = parse_amount(amount_text)
    category = normalize_category(category_text)
    description = normalize_description(description_text)
    date_iso = parse_date(date_text, today)
    return db.add_expense(conn, amount, category, description, date_iso)


def get_expenses(conn: sqlite3.Connection) -> List[Dict]:
    """Все записи (новые сверху)."""
    return db.get_all_expenses(conn)


def delete_expense(conn: sqlite3.Connection, id_text: str) -> int:
    """Удаляет запись по номеру. Возвращает удаленный id."""
    expense_id = parse_id(id_text)
    if not db.delete_expense(conn, expense_id):
        raise ValueError("Запись №{} не найдена".format(expense_id))
    return expense_id


def update_expense(conn: sqlite3.Connection, id_text: str,
                   amount_text: Optional[str] = None,
                   description_text: Optional[str] = None) -> Dict:
    """Меняет сумму и/или описание записи.

    None означает «оставить как было». Пустая строка в описании очищает его.
    Возвращает обновленную запись.
    """
    if amount_text is None and description_text is None:
        raise ValueError("Нечего изменять: не указаны ни сумма, ни описание")
    expense_id = parse_id(id_text)
    current = db.get_expense(conn, expense_id)
    if current is None:
        raise ValueError("Запись №{} не найдена".format(expense_id))
    amount = current["amount"] if amount_text is None else parse_amount(amount_text)
    description = (current["description"] if description_text is None
                   else normalize_description(description_text))
    db.update_expense(conn, expense_id, amount, description)
    return db.get_expense(conn, expense_id)


def calculate_statistics(conn: sqlite3.Connection) -> Dict:
    """Собирает статистику: итог, среднее за день, доли по категориям."""
    total = db.get_total(conn)
    count = db.count_expenses(conn)
    days = db.count_days(conn)
    by_category = []
    for category, cat_total in db.get_totals_by_category(conn):
        percent = round(cat_total * 100 / total, 1) if total else 0.0
        by_category.append(
            {"category": category, "total": cat_total, "percent": percent}
        )
    average_per_day = (total + days // 2) // days if days else 0
    return {
        "total": total,
        "count": count,
        "days": days,
        "average_per_day": average_per_day,
        "by_category": by_category,
        "top_category": by_category[0]["category"] if by_category else None,
    }
