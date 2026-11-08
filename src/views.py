import json
import logging
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, TypedDict, TypeGuard

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
SETTINGS_FILE = BASE_DIR / "user_settings.json"
logger = logging.getLogger(__name__)


def is_valid_amount(value: Any) -> TypeGuard[int | float]:
    """Проверяет, что сумма является конечным числом."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


class CategoryAmount(TypedDict):
    category: str
    amount: int


def parse_operation_date(value: Any) -> datetime | None:
    """Преобразует дату операции в datetime."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)

    if not isinstance(value, str):
        return None

    for date_format in (
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(value, date_format)
        except ValueError:
            continue

    return None


def get_greeting(date_time: str) -> str:
    """Возвращает приветствие в зависимости от времени суток."""
    hour = datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S").hour

    if 6 <= hour < 12:
        return "Доброе утро"
    if 12 <= hour < 18:
        return "Добрый день"
    if 18 <= hour < 23:
        return "Добрый вечер"
    return "Доброй ночи"


def load_user_settings() -> dict[str, list[str]]:
    """Загружает список валют и акций из файла настроек."""
    try:
        with SETTINGS_FILE.open("r", encoding="utf-8") as file:
            settings = json.load(file)
    except OSError, json.JSONDecodeError:
        logger.exception("Не удалось прочитать пользовательские настройки")
        return {"user_currencies": [], "user_stocks": []}

    if not isinstance(settings, dict):
        return {"user_currencies": [], "user_stocks": []}

    currencies = settings.get("user_currencies", [])
    stocks = settings.get("user_stocks", [])

    return {
        "user_currencies": (
            [item for item in currencies if isinstance(item, str)]
            if isinstance(currencies, list)
            else []
        ),
        "user_stocks": (
            [item for item in stocks if isinstance(item, str)]
            if isinstance(stocks, list)
            else []
        ),
    }


def filter_transactions_by_month(
    transactions: list[dict[str, Any]],
    date_time: str,
) -> list[dict[str, Any]]:
    """Оставляет операции с начала месяца по указанную дату включительно."""
    end_date = datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")
    start_date = end_date.replace(day=1, hour=0, minute=0, second=0)
    filtered: list[dict[str, Any]] = []

    for transaction in transactions:
        operation_date = parse_operation_date(transaction.get("Дата операции"))
        if operation_date is not None and start_date <= operation_date <= end_date:
            filtered.append(transaction)

    return filtered


def home_page(
    transactions: list[dict[str, Any]],
    date_time: str,
) -> dict[str, Any]:
    """Формирует JSON-данные главной страницы за текущий месяц."""
    period_transactions = filter_transactions_by_month(transactions, date_time)
    settings = load_user_settings()

    return {
        "greeting": get_greeting(date_time),
        "cards": get_cards_data(period_transactions),
        "top_transactions": get_top_transactions(period_transactions),
        "currency_rates": get_currency_rates(settings["user_currencies"]),
        "stock_prices": get_stock_prices(settings["user_stocks"]),
    }


def get_top_transactions(
    transactions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Возвращает до пяти крупнейших операций по сумме платежа."""
    valid_transactions: list[dict[str, Any]] = []

    for transaction in transactions:
        if transaction.get("Статус") != "OK":
            continue

        amount = transaction.get("Сумма платежа")
        operation_date = parse_operation_date(transaction.get("Дата операции"))

        if not is_valid_amount(amount) or operation_date is None:
            continue

        valid_transactions.append(
            {
                "date": operation_date.strftime("%d.%m.%Y"),
                "amount": float(amount),
                "category": transaction.get("Категория", ""),
                "description": transaction.get("Описание", ""),
            }
        )

    valid_transactions.sort(
        key=lambda transaction: transaction["amount"],
        reverse=True,
    )
    return valid_transactions[:5]


def get_cards_data(
    transactions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Возвращает расходы и кешбэк по каждой карте."""
    cards: dict[str, float] = defaultdict(float)

    for transaction in transactions:
        if transaction.get("Статус") != "OK":
            continue

        card_number = transaction.get("Номер карты")
        amount = transaction.get("Сумма платежа")

        if not isinstance(card_number, str):
            continue
        if not is_valid_amount(amount):
            continue
        if amount >= 0:
            continue

        digits = "".join(character for character in card_number if character.isdigit())
        if len(digits) < 4:
            continue

        cards[digits[-4:]] += abs(float(amount))

    return [
        {
            "last_digits": last_digits,
            "total_spent": round(total_spent, 2),
            "cashback": round(total_spent / 100, 2),
        }
        for last_digits, total_spent in cards.items()
    ]


def get_currency_rates(currencies: list[str]) -> list[dict[str, Any]]:
    """Получает курсы валют в рублях."""
    if not currencies:
        return []

    try:
        response = requests.get("https://open.er-api.com/v6/latest/RUB", timeout=5)
        response.raise_for_status()
        rates = response.json().get("rates", {})
        result: list[dict[str, Any]] = []

        for currency in currencies:
            rate = rates.get(currency)
            if is_valid_amount(rate) and rate > 0:
                rub_rate = round(1 / rate, 2)
                if rub_rate > 0:
                    result.append({"currency": currency, "rate": float(rub_rate)})

        return result
    except (
        requests.RequestException,
        ValueError,
        TypeError,
        AttributeError,
    ):
        logger.exception("Не удалось получить курсы валют")
        return []


def get_stock_prices(stocks: list[str]) -> list[dict[str, Any]]:
    """Получает текущие цены акций."""
    result: list[dict[str, Any]] = []

    for stock in stocks:
        try:
            url = (
                "https://query1.finance.yahoo.com/v8/finance/chart/"
                f"{stock}?range=1d&interval=1d"
            )
            response = requests.get(
                url,
                timeout=5,
                headers={"User-Agent": "Mozilla/5.0"},
            )
            response.raise_for_status()
            chart_result = response.json()["chart"]["result"]
            if not chart_result:
                continue

            price = chart_result[0]["meta"].get("regularMarketPrice")
            if is_valid_amount(price) and price > 0:
                result.append({"stock": stock, "price": round(float(price), 2)})
        except (
            requests.RequestException,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
        ):
            logger.exception("Не удалось получить цену акции: %s", stock)
            continue

    return result


def events_page(
    transactions: list[dict[str, Any]],
    date_time: str,
    period: str = "M",
) -> dict[str, Any]:
    """Формирует данные страницы событий за выбранный период."""
    end_date = datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")

    if period == "W":
        start_date = (end_date - timedelta(days=end_date.weekday())).replace(
            hour=0, minute=0, second=0
        )
    elif period == "M":
        start_date = end_date.replace(day=1, hour=0, minute=0, second=0)
    elif period == "Y":
        start_date = end_date.replace(month=1, day=1, hour=0, minute=0, second=0)
    elif period == "ALL":
        start_date = datetime.min
    else:
        raise ValueError("Период должен быть W, M, Y или ALL")

    expenses: dict[str, float] = defaultdict(float)
    income: dict[str, float] = defaultdict(float)

    for transaction in transactions:
        if transaction.get("Статус") != "OK":
            continue

        operation_date = parse_operation_date(transaction.get("Дата операции"))
        if operation_date is None or not start_date <= operation_date <= end_date:
            continue

        amount = transaction.get("Сумма платежа")
        if not is_valid_amount(amount):
            continue

        category = transaction.get("Категория", "Без категории")
        if not isinstance(category, str) or not category:
            category = "Без категории"

        if amount < 0:
            expenses[category] += abs(float(amount))
        elif amount > 0:
            income[category] += float(amount)

    transfers_and_cash: list[CategoryAmount] = [
        {"category": category, "amount": round(expenses[category])}
        for category in ("Наличные", "Переводы")
        if category in expenses
    ]
    transfers_and_cash.sort(key=lambda item: item["amount"], reverse=True)

    regular_expenses: list[CategoryAmount] = [
        {"category": category, "amount": round(amount)}
        for category, amount in expenses.items()
        if category not in ("Наличные", "Переводы")
    ]
    regular_expenses.sort(key=lambda item: item["amount"], reverse=True)

    main_expenses: list[CategoryAmount] = regular_expenses[:7]
    remaining_expenses = regular_expenses[7:]
    if remaining_expenses:
        main_expenses.append(
            {
                "category": "Остальное",
                "amount": sum(item["amount"] for item in remaining_expenses),
            }
        )

    main_income: list[CategoryAmount] = [
        {"category": category, "amount": round(amount)}
        for category, amount in income.items()
    ]
    main_income.sort(key=lambda item: item["amount"], reverse=True)

    settings = load_user_settings()
    return {
        "expenses": {
            "total_amount": round(sum(expenses.values())),
            "main": main_expenses,
            "transfers_and_cash": transfers_and_cash,
        },
        "income": {
            "total_amount": round(sum(income.values())),
            "main": main_income,
        },
        "currency_rates": get_currency_rates(settings["user_currencies"]),
        "stock_prices": get_stock_prices(settings["user_stocks"]),
    }
