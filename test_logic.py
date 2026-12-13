"""Тесты для logic.py (используется БД в памяти)."""
from datetime import date

import pytest

import db
import logic

TODAY = date(2026, 3, 15)


@pytest.fixture
def conn():
    connection = db.get_connection(":memory:")
    db.init_db(connection)
    yield connection
    connection.close()


@pytest.mark.parametrize("text, expected", [
    ("150", 15000),
    ("99.90", 9990),
    ("99,9", 9990),
    (" 1 000 ", 100000),
    ("0.01", 1),
])
def test_parse_amount_ok(text, expected):
    assert logic.parse_amount(text) == expected


@pytest.mark.parametrize("text", [
    "", "abc", "0", "-5", "10.555", "nan", "inf", "99999999999",
])
def test_parse_amount_errors(text):
    with pytest.raises(ValueError):
        logic.parse_amount(text)


@pytest.mark.parametrize("cents, expected", [
    (0, "0.00"), (5, "0.05"), (9990, "99.90"), (123450, "1 234.50"),
])
def test_format_amount(cents, expected):
    assert logic.format_amount(cents) == expected


def test_parse_date_default_is_today():
    assert logic.parse_date("", TODAY) == "2026-03-15"


def test_parse_date_ok():
    assert logic.parse_date("2026-01-31", TODAY) == "2026-01-31"


@pytest.mark.parametrize("text", ["15.03.2026", "2026-13-01", "2026-02-30", "вчера"])
def test_parse_date_bad_format(text):
    with pytest.raises(ValueError):
        logic.parse_date(text, TODAY)


def test_parse_date_future():
    with pytest.raises(ValueError):
        logic.parse_date("2026-03-16", TODAY)


def test_normalize_category():
    assert logic.normalize_category("  еДА  ") == "Еда"
    assert logic.normalize_category("кафе   и   рестораны") == "Кафе и рестораны"


def test_normalize_category_errors():
    with pytest.raises(ValueError):
        logic.normalize_category("   ")
    with pytest.raises(ValueError):
        logic.normalize_category("а" * (logic.MAX_CATEGORY_LEN + 1))


def test_normalize_description():
    assert logic.normalize_description("") == ""
    assert logic.normalize_description("  обед  в  кафе ") == "обед в кафе"
    with pytest.raises(ValueError):
        logic.normalize_description("а" * (logic.MAX_DESCRIPTION_LEN + 1))


@pytest.mark.parametrize("text", ["abc", "0", "-1", "1.5", ""])
def test_parse_id_errors(text):
    with pytest.raises(ValueError):
        logic.parse_id(text)


def test_add_expense_saves_normalized_data(conn):
    new_id = logic.add_expense(conn, "99,90", "еда", " обед ", "2026-03-10", TODAY)
    saved = logic.get_expenses(conn)[0]
    assert saved["id"] == new_id
    assert saved["amount"] == 9990
    assert saved["category"] == "Еда"
    assert saved["description"] == "обед"
    assert saved["date"] == "2026-03-10"


def test_add_expense_invalid_saves_nothing(conn):
    with pytest.raises(ValueError):
        logic.add_expense(conn, "abc", "Еда", "", "", TODAY)
    assert logic.get_expenses(conn) == []


def test_delete_expense(conn):
    new_id = logic.add_expense(conn, "100", "Еда", today=TODAY)
    assert logic.delete_expense(conn, str(new_id)) == new_id
    assert logic.get_expenses(conn) == []


def test_delete_missing_expense(conn):
    with pytest.raises(ValueError):
        logic.delete_expense(conn, "42")


def test_statistics_empty(conn):
    stats = logic.calculate_statistics(conn)
    assert stats["total"] == 0
    assert stats["count"] == 0
    assert stats["average_per_day"] == 0
    assert stats["by_category"] == []
    assert stats["top_category"] is None


def test_statistics(conn):
    logic.add_expense(conn, "100", "Еда", "", "2026-03-10", TODAY)
    logic.add_expense(conn, "200", "еда", "", "2026-03-10", TODAY)
    logic.add_expense(conn, "700", "Транспорт", "", "2026-03-11", TODAY)
    stats = logic.calculate_statistics(conn)
    assert stats["total"] == 100000
    assert stats["count"] == 3
    assert stats["days"] == 2
    assert stats["average_per_day"] == 50000
    assert stats["top_category"] == "Транспорт"
    assert stats["by_category"] == [
        {"category": "Транспорт", "total": 70000, "percent": 70.0},
        {"category": "Еда", "total": 30000, "percent": 30.0},
    ]


def test_update_amount_only(conn):
    new_id = logic.add_expense(conn, "100", "Еда", "обед", "2026-03-10", TODAY)
    updated = logic.update_expense(conn, str(new_id), amount_text="250,50")
    assert updated["amount"] == 25050
    assert updated["description"] == "обед"


def test_update_description_only(conn):
    new_id = logic.add_expense(conn, "100", "Еда", "обед", "2026-03-10", TODAY)
    updated = logic.update_expense(conn, str(new_id), description_text="  ужин ")
    assert updated["amount"] == 10000
    assert updated["description"] == "ужин"


def test_update_both_and_clear_description(conn):
    new_id = logic.add_expense(conn, "100", "Еда", "обед", "2026-03-10", TODAY)
    updated = logic.update_expense(conn, str(new_id), "300", "")
    assert updated["amount"] == 30000
    assert updated["description"] == ""


def test_update_keeps_category_and_date(conn):
    new_id = logic.add_expense(conn, "100", "Еда", "обед", "2026-03-10", TODAY)
    updated = logic.update_expense(conn, str(new_id), "200")
    assert updated["category"] == "Еда"
    assert updated["date"] == "2026-03-10"


def test_update_statistics_follow(conn):
    new_id = logic.add_expense(conn, "100", "Еда", "", "2026-03-10", TODAY)
    logic.update_expense(conn, str(new_id), "400")
    assert logic.calculate_statistics(conn)["total"] == 40000


def test_update_nothing_to_change(conn):
    new_id = logic.add_expense(conn, "100", "Еда", today=TODAY)
    with pytest.raises(ValueError):
        logic.update_expense(conn, str(new_id))


def test_update_missing_expense(conn):
    with pytest.raises(ValueError):
        logic.update_expense(conn, "42", "100")


def test_update_invalid_amount_changes_nothing(conn):
    new_id = logic.add_expense(conn, "100", "Еда", "обед", "2026-03-10", TODAY)
    with pytest.raises(ValueError):
        logic.update_expense(conn, str(new_id), "-5", "ужин")
    saved = logic.get_expenses(conn)[0]
    assert saved["amount"] == 10000
    assert saved["description"] == "обед"


def test_update_invalid_id(conn):
    with pytest.raises(ValueError):
        logic.update_expense(conn, "abc", "100")
