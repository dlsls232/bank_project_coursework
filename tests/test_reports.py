from src.reports import spending_by_category


def test_spending_by_category_uses_three_month_period(transactions):
    result = spending_by_category(transactions, "Продукты", "2025-05-31")
    assert result == {"Продукты": 1300.0}


def test_spending_by_category_ignores_income(transactions):
    result = spending_by_category(transactions, "Поступления", "2025-05-31")
    assert result == {}


def test_spending_by_category_ignores_other_status(transactions):
    data = [
        {
            "Дата операции": "10.05.2025 12:00:00",
            "Статус": "FAILED",
            "Категория": "Продукты",
            "Сумма платежа": -100.0,
        }
    ]
    assert spending_by_category(data, "Продукты", "2025-05-31") == {}


def test_spending_by_category_ignores_invalid_dates():
    data = [
        {
            "Дата операции": "неверная дата",
            "Статус": "OK",
            "Категория": "Продукты",
            "Сумма платежа": -100.0,
        }
    ]
    assert spending_by_category(data, "Продукты", "2025-05-31") == {}
