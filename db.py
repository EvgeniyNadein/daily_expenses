"""Работа с базой данных SQLite.

Суммы хранятся в базе целым числом копеек, чтобы не терять точность
на вещественных числах.
"""
import sqlite3
from typing import Dict, List, Optional, Tuple

DEFAULT_DB_NAME = "expenses.db"


def get_connection(db_path: str = DEFAULT_DB_NAME) -> sqlite3.Connection:
    """Открывает соединение с БД."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Создает таблицу расходов, если ее еще нет."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS expenses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            amount      INTEGER NOT NULL CHECK (amount > 0),
            category    TEXT    NOT NULL,
            description TEXT    NOT NULL DEFAULT '',
            date        TEXT    NOT NULL
        )
        """
    )
    conn.commit()


def add_expense(conn: sqlite3.Connection, amount: int, category: str,
                description: str, date: str) -> int:
    """Добавляет запись и возвращает ее id. Сумма - в копейках, дата - YYYY-MM-DD."""
    cursor = conn.execute(
        "INSERT INTO expenses (amount, category, description, date) "
        "VALUES (?, ?, ?, ?)",
        (amount, category, description, date),
    )
    conn.commit()
    return cursor.lastrowid


def get_expense(conn: sqlite3.Connection, expense_id: int) -> Optional[Dict]:
    """Возвращает одну запись или None, если ее нет."""
    row = conn.execute(
        "SELECT id, amount, category, description, date "
        "FROM expenses WHERE id = ?", (expense_id,)
    ).fetchone()
    return dict(row) if row else None


def update_expense(conn: sqlite3.Connection, expense_id: int, amount: int,
                   description: str) -> bool:
    """Меняет сумму (в копейках) и описание. True, если запись существовала."""
    cursor = conn.execute(
        "UPDATE expenses SET amount = ?, description = ? WHERE id = ?",
        (amount, description, expense_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def get_all_expenses(conn: sqlite3.Connection) -> List[Dict]:
    """Возвращает все записи: сначала новые."""
    rows = conn.execute(
        "SELECT id, amount, category, description, date "
        "FROM expenses ORDER BY date DESC, id DESC"
    ).fetchall()
    return [dict(row) for row in rows]


def delete_expense(conn: sqlite3.Connection, expense_id: int) -> bool:
    """Удаляет запись. Возвращает True, если запись существовала."""
    cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    return cursor.rowcount > 0


def get_total(conn: sqlite3.Connection) -> int:
    """Общая сумма всех расходов (в копейках)."""
    row = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses").fetchone()
    return row[0]


def count_expenses(conn: sqlite3.Connection) -> int:
    """Количество записей."""
    return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]


def count_days(conn: sqlite3.Connection) -> int:
    """Количество разных дат, в которые были расходы."""
    return conn.execute("SELECT COUNT(DISTINCT date) FROM expenses").fetchone()[0]


def get_totals_by_category(conn: sqlite3.Connection) -> List[Tuple[str, int]]:
    """Суммы по категориям (в копейках), от большей к меньшей."""
    rows = conn.execute(
        "SELECT category, SUM(amount) AS total FROM expenses "
        "GROUP BY category ORDER BY total DESC, category ASC"
    ).fetchall()
    return [(row["category"], row["total"]) for row in rows]
