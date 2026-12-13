"""Тесты для db.py"""
import sqlite3

import pytest

import db


@pytest.fixture
def conn():
    connection = db.get_connection(":memory:")
    db.init_db(connection)
    yield connection
    connection.close()


def test_init_db_is_idempotent(conn):
    db.init_db(conn)  # повторный вызов не должен падать
    assert db.get_all_expenses(conn) == []


def test_add_and_get(conn):
    new_id = db.add_expense(conn, 15050, "Еда", "Обед", "2026-03-10")
    expenses = db.get_all_expenses(conn)
    assert len(expenses) == 1
    assert expenses[0] == {
        "id": new_id, "amount": 15050, "category": "Еда",
        "description": "Обед", "date": "2026-03-10",
    }


def test_order_newest_first(conn):
    db.add_expense(conn, 100, "Еда", "", "2026-03-01")
    db.add_expense(conn, 200, "Еда", "", "2026-03-05")
    dates = [e["date"] for e in db.get_all_expenses(conn)]
    assert dates == ["2026-03-05", "2026-03-01"]


def test_delete_existing_and_missing(conn):
    new_id = db.add_expense(conn, 100, "Еда", "", "2026-03-01")
    assert db.delete_expense(conn, new_id) is True
    assert db.delete_expense(conn, new_id) is False
    assert db.get_all_expenses(conn) == []


def test_totals(conn):
    db.add_expense(conn, 1000, "Еда", "", "2026-03-01")
    db.add_expense(conn, 500, "Еда", "", "2026-03-01")
    db.add_expense(conn, 3000, "Транспорт", "", "2026-03-02")
    assert db.get_total(conn) == 4500
    assert db.count_expenses(conn) == 3
    assert db.count_days(conn) == 2
    assert db.get_totals_by_category(conn) == [("Транспорт", 3000), ("Еда", 1500)]


def test_empty_totals(conn):
    assert db.get_total(conn) == 0
    assert db.count_expenses(conn) == 0
    assert db.count_days(conn) == 0
    assert db.get_totals_by_category(conn) == []


def test_amount_must_be_positive(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.add_expense(conn, 0, "Еда", "", "2026-03-01")


def test_get_expense(conn):
    new_id = db.add_expense(conn, 100, "Еда", "Обед", "2026-03-01")
    assert db.get_expense(conn, new_id)["description"] == "Обед"
    assert db.get_expense(conn, 999) is None


def test_update_expense(conn):
    new_id = db.add_expense(conn, 100, "Еда", "Обед", "2026-03-01")
    assert db.update_expense(conn, new_id, 250, "Ужин") is True
    saved = db.get_expense(conn, new_id)
    assert saved["amount"] == 250
    assert saved["description"] == "Ужин"
    assert saved["category"] == "Еда"
    assert saved["date"] == "2026-03-01"


def test_update_missing_expense(conn):
    assert db.update_expense(conn, 999, 100, "x") is False
