"""Консольный интерфейс приложения «Учет ежедневных расходов»."""
import os
import sys
from typing import Callable

import db
import logic

DB_PATH = os.environ.get(
    "EXPENSES_DB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), db.DEFAULT_DB_NAME),
)

MENU = """
===== Учет ежедневных расходов =====
1. Добавить запись
2. Показать все записи
3. Показать статистику
4. Удалить запись
5. Изменить запись (сумма, описание)
0. Выход
"""


def ask(prompt: str, check: Callable[[str], object]) -> str:
    """Спрашивает значение, пока оно не пройдет проверку."""
    while True:
        text = input(prompt)
        try:
            check(text)
        except ValueError as error:
            print("Ошибка: {}".format(error))
            continue
        return text


def add_record(conn) -> None:
    amount = ask("Сумма (например 150 или 99.90): ", logic.parse_amount)
    category = ask("Категория (например Еда, Транспорт): ", logic.normalize_category)
    description = ask("Описание (можно пропустить): ", logic.normalize_description)
    date_text = ask("Дата ГГГГ-ММ-ДД (Enter - сегодня): ", logic.parse_date)
    expense_id = logic.add_expense(conn, amount, category, description, date_text)
    print("Запись №{} добавлена.".format(expense_id))


def show_records(conn) -> None:
    expenses = logic.get_expenses(conn)
    if not expenses:
        print("Записей пока нет.")
        return
    print("{:<5} {:<12} {:<18} {:>14}  {}".format(
        "№", "Дата", "Категория", "Сумма", "Описание"))
    print("-" * 70)
    for item in expenses:
        print("{:<5} {:<12} {:<18} {:>14}  {}".format(
            item["id"], item["date"], item["category"],
            logic.format_amount(item["amount"]), item["description"]))


def show_statistics(conn) -> None:
    stats = logic.calculate_statistics(conn)
    if stats["count"] == 0:
        print("Записей пока нет, статистика пуста.")
        return
    print("Записей: {}".format(stats["count"]))
    print("Дней с расходами: {}".format(stats["days"]))
    print("Всего потрачено: {}".format(logic.format_amount(stats["total"])))
    print("В среднем за день: {}".format(logic.format_amount(stats["average_per_day"])))
    print("Больше всего трат: {}".format(stats["top_category"]))
    print("\nПо категориям:")
    for item in stats["by_category"]:
        print("  {:<18} {:>14}  {:>5}%".format(
            item["category"], logic.format_amount(item["total"]), item["percent"]))


def delete_record(conn) -> None:
    id_text = ask("Номер записи для удаления: ", logic.parse_id)
    try:
        expense_id = logic.delete_expense(conn, id_text)
    except ValueError as error:
        print("Ошибка: {}".format(error))
        return
    print("Запись №{} удалена.".format(expense_id))


def edit_record(conn) -> None:
    id_text = ask("Номер записи для изменения: ", logic.parse_id)
    current = db.get_expense(conn, logic.parse_id(id_text))
    if current is None:
        print("Ошибка: Запись №{} не найдена".format(logic.parse_id(id_text)))
        return
    print("Текущая сумма: {}".format(logic.format_amount(current["amount"])))
    print("Текущее описание: {}".format(current["description"] or "(пусто)"))
    amount = ask("Новая сумма (Enter - оставить): ",
                 lambda t: logic.parse_amount(t) if t.strip() else None)
    description = ask("Новое описание (Enter - оставить, '-' - очистить): ",
                      lambda t: logic.normalize_description(t) if t.strip() != "-" else "")
    amount_arg = amount if amount.strip() else None
    if description.strip() == "":
        description_arg = None
    elif description.strip() == "-":
        description_arg = ""
    else:
        description_arg = description
    if amount_arg is None and description_arg is None:
        print("Изменений нет.")
        return
    updated = logic.update_expense(conn, id_text, amount_arg, description_arg)
    print("Запись №{} обновлена: сумма {}, описание: {}".format(
        updated["id"], logic.format_amount(updated["amount"]),
        updated["description"] or "(пусто)"))


ACTIONS = {
    "1": add_record,
    "2": show_records,
    "3": show_statistics,
    "4": delete_record,
    "5": edit_record,
}


def main() -> None:
    conn = db.get_connection(DB_PATH)
    db.init_db(conn)
    try:
        while True:
            print(MENU)
            choice = input("Выберите пункт: ").strip()
            if choice == "0":
                print("До свидания!")
                break
            action = ACTIONS.get(choice)
            if action is None:
                print("Нет такого пункта, введите число от 0 до 5.")
                continue
            action(conn)
    except (KeyboardInterrupt, EOFError):
        print("\nВыход.")
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
