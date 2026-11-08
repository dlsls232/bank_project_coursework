from unittest.mock import patch

import pytest

from src.views import (
    events_page,
    filter_transactions_by_month,
    get_cards_data,
    get_greeting,
    get_top_transactions,
    home_page,
)


def test_get_greeting_boundaries():
    assert get_greeting("2025-01-01 05:59:00") == "Доброй ночи"
    assert get_greeting("2025-01-01 06:00:00") == "Доброе утро"
    assert get_greeting("2025-01-01 12:00:00") == "Добрый день"
    assert get_greeting("2025-01-01 18:00:00") == "Добрый вечер"
    assert get_greeting("2025-01-01 23:00:00") == "Доброй ночи"


def test_filter_transactions_by_month(transactions):
    result = filter_transactions_by_month(transactions, "2025-05-10 23:59:59")
    assert len(result) == 2
    assert all("Апрель" not in item["Описание"] for item in result)


def test_get_cards_data_calculates_one_percent_cashback(transactions):
    from src.views import filter_transactions_by_month

    result = get_cards_data(
        filter_transactions_by_month(transactions, "2025-05-31 23:59:59")
    )
    assert result == [{"last_digits": "1234", "total_spent": 400.0, "cashback": 4.0}]


def test_get_top_transactions_uses_payment_amount_and_limits_to_five():
    amounts = [500.0, 700.0, -1000.0, 300.0, -400.0, 600.0, 200.0]
    data = [
        {
            "Дата операции": f"{day:02d}.05.2025 12:00:00",
            "Статус": "OK",
            "Сумма платежа": amount,
            "Категория": "Покупки",
            "Описание": f"Операция {day}",
        }
        for day, amount in enumerate(amounts, start=1)
    ]
    result = get_top_transactions(data)
    assert len(result) == 5
    assert [item["amount"] for item in result] == [700, 600, 500, 300, 200]
    assert result[0]["date"] == "02.05.2025"


def test_get_top_transactions_skips_invalid_data():
    data = [
        {
            "Дата операции": "неверная дата",
            "Статус": "OK",
            "Сумма платежа": -10,
        }
    ]
    assert get_top_transactions(data) == []


def test_home_page_filters_month_and_calls_api(transactions):
    with (
        patch(
            "src.views.load_user_settings",
            return_value={"user_currencies": ["USD"], "user_stocks": ["AAPL"]},
        ),
        patch(
            "src.views.get_currency_rates",
            return_value=[{"currency": "USD", "rate": 90.0}],
        ),
        patch(
            "src.views.get_stock_prices",
            return_value=[{"stock": "AAPL", "price": 200.0}],
        ),
    ):
        result = home_page(transactions, "2025-05-31 23:59:59")

    assert result["greeting"] == "Доброй ночи"
    assert result["cards"] == [
        {"last_digits": "1234", "total_spent": 400.0, "cashback": 4.0}
    ]
    assert len(result["top_transactions"]) == 3
    assert result["currency_rates"][0]["currency"] == "USD"
    assert result["stock_prices"][0]["stock"] == "AAPL"


def test_events_page_month_period_and_groups(transactions):
    with (
        patch(
            "src.views.load_user_settings",
            return_value={"user_currencies": [], "user_stocks": []},
        ),
        patch("src.views.get_currency_rates", return_value=[]),
        patch("src.views.get_stock_prices", return_value=[]),
    ):
        result = events_page(transactions, "2025-05-31 23:59:59", "M")

    assert result["expenses"]["total_amount"] == 400
    assert result["expenses"]["main"] == [{"category": "Продукты", "amount": 400}]
    assert result["income"]["total_amount"] == 500
    assert result["income"]["main"] == [{"category": "Поступления", "amount": 500}]


def test_events_page_week_period_excludes_previous_week(transactions):
    with (
        patch(
            "src.views.load_user_settings",
            return_value={"user_currencies": [], "user_stocks": []},
        ),
        patch("src.views.get_currency_rates", return_value=[]),
        patch("src.views.get_stock_prices", return_value=[]),
    ):
        result = events_page(transactions, "2025-05-12 23:59:59", "W")

    assert result["expenses"]["total_amount"] == 0
    assert result["income"]["total_amount"] == 500


def test_events_page_groups_more_than_seven_categories():
    data = [
        {
            "Дата операции": "10.05.2025 12:00:00",
            "Статус": "OK",
            "Сумма платежа": -(index + 1) * 100,
            "Категория": f"Категория {index}",
        }
        for index in range(9)
    ]
    with (
        patch(
            "src.views.load_user_settings",
            return_value={"user_currencies": [], "user_stocks": []},
        ),
        patch("src.views.get_currency_rates", return_value=[]),
        patch("src.views.get_stock_prices", return_value=[]),
    ):
        result = events_page(data, "2025-05-31 23:59:59")

    main = result["expenses"]["main"]
    assert len(main) == 8
    assert main[-1] == {"category": "Остальное", "amount": 300}
    assert main[0] == {"category": "Категория 8", "amount": 900}


def test_events_page_invalid_period_raises(transactions):
    with pytest.raises(ValueError):
        events_page(transactions, "2025-05-31 23:59:59", "Q")


def test_currency_api_handles_request_error():
    import requests

    from src.views import get_currency_rates

    with patch(
        "src.views.requests.get",
        side_effect=requests.RequestException("network"),
    ):
        assert get_currency_rates(["USD"]) == []


def test_currency_rates_returns_configured_currencies():
    from src.views import get_currency_rates

    with patch("src.views.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {"rates": {"USD": 0.01, "EUR": 0.02}}
        result = get_currency_rates(["USD", "EUR"])

    assert result == [
        {"currency": "USD", "rate": 100.0},
        {"currency": "EUR", "rate": 50.0},
    ]


def test_stock_prices_returns_price():
    from src.views import get_stock_prices

    with patch("src.views.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "chart": {"result": [{"meta": {"regularMarketPrice": 201.456}}]}
        }
        result = get_stock_prices(["AAPL"])

    assert result == [{"stock": "AAPL", "price": 201.46}]


def test_events_page_separates_transfers_and_cash():
    data = [
        {
            "Дата операции": "10.05.2025 12:00:00",
            "Статус": "OK",
            "Сумма платежа": -100.0,
            "Категория": "Наличные",
        },
        {
            "Дата операции": "10.05.2025 12:00:00",
            "Статус": "OK",
            "Сумма платежа": -50.0,
            "Категория": "Переводы",
        },
        {
            "Дата операции": "10.05.2025 12:00:00",
            "Статус": "OK",
            "Сумма платежа": -200.0,
            "Категория": "Покупки",
        },
    ]
    with (
        patch(
            "src.views.load_user_settings",
            return_value={"user_currencies": [], "user_stocks": []},
        ),
        patch("src.views.get_currency_rates", return_value=[]),
        patch("src.views.get_stock_prices", return_value=[]),
    ):
        result = events_page(data, "2025-05-31 23:59:59")

    assert result["expenses"]["total_amount"] == 350
    assert result["expenses"]["main"] == [{"category": "Покупки", "amount": 200}]
    assert result["expenses"]["transfers_and_cash"] == [
        {"category": "Наличные", "amount": 100},
        {"category": "Переводы", "amount": 50},
    ]
