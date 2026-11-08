from unittest.mock import patch

import pandas as pd

from src.main import load_transactions, main


def test_load_transactions_converts_excel_rows_to_dicts(tmp_path):
    file_path = tmp_path / "operations.xls"
    with patch(
        "src.main.pd.read_excel",
        return_value=pd.DataFrame([{"Категория": "Продукты", "Сумма платежа": -100.0}]),
    ) as read_excel:
        result = load_transactions(file_path)

    read_excel.assert_called_once_with(file_path)
    assert result == [{"Категория": "Продукты", "Сумма платежа": -100.0}]


def test_main_handles_file_loading_error(capsys):
    with patch("src.main.load_transactions", side_effect=OSError("Файл не найден")):
        main()

    assert "Не удалось загрузить файл с операциями" in capsys.readouterr().out


def test_main_home_page(capsys):
    transactions = [{"Категория": "Продукты"}]
    with (
        patch("src.main.load_transactions", return_value=transactions),
        patch("builtins.input", side_effect=["2025-05-31 12:00:00", "1"]),
        patch("src.main.home_page", return_value={"greeting": "Добрый день"}) as home,
    ):
        main()

    home.assert_called_once_with(transactions, "2025-05-31 12:00:00")
    assert "Добрый день" in capsys.readouterr().out


def test_main_events_page(capsys):
    transactions = [{"Категория": "Продукты"}]
    with (
        patch("src.main.load_transactions", return_value=transactions),
        patch("builtins.input", side_effect=["2025-05-31 12:00:00", "2", "w"]),
        patch("src.main.events_page", return_value={"expenses": 100}) as events,
    ):
        main()

    events.assert_called_once_with(transactions, "2025-05-31 12:00:00", "W")
    assert "expenses" in capsys.readouterr().out


def test_main_events_page_uses_default_period(capsys):
    transactions = []
    with (
        patch("src.main.load_transactions", return_value=transactions),
        patch("builtins.input", side_effect=["2025-05-31 12:00:00", "2", ""]),
        patch("src.main.events_page", return_value={}) as events,
    ):
        main()

    events.assert_called_once_with(transactions, "2025-05-31 12:00:00", "M")


def test_main_simple_search(capsys):
    transactions = [{"Категория": "Продукты"}]
    with (
        patch("src.main.load_transactions", return_value=transactions),
        patch("builtins.input", side_effect=["2025-05-31 12:00:00", "3", "продукты"]),
        patch("src.main.simple_search", return_value=transactions) as search,
    ):
        main()

    search.assert_called_once_with(transactions, "продукты")
    assert "Продукты" in capsys.readouterr().out


def test_main_spending_by_category(capsys):
    transactions = [{"Категория": "Продукты"}]
    with (
        patch("src.main.load_transactions", return_value=transactions),
        patch("builtins.input", side_effect=["2025-05-31 12:00:00", "4", "Продукты"]),
        patch(
            "src.main.spending_by_category",
            return_value={"Продукты": 100.0},
        ) as report,
    ):
        main()

    report.assert_called_once_with(transactions, "Продукты", "2025-05-31")
    assert "Продукты" in capsys.readouterr().out


def test_main_unknown_choice(capsys):
    with (
        patch("src.main.load_transactions", return_value=[]),
        patch("builtins.input", side_effect=["2025-05-31 12:00:00", "5"]),
    ):
        main()

    assert "Неизвестный раздел" in capsys.readouterr().out
