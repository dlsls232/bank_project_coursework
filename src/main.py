import json
from pathlib import Path
from typing import Any, cast

import pandas as pd

from src.reports import spending_by_category
from src.services import simple_search
from src.views import events_page, home_page

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "operations.xls"


def load_transactions(
    file_path: Path = DATA_FILE,
) -> list[dict[str, Any]]:
    """Читает Excel-файл и возвращает операции в виде списка словарей.

    Путь к файлу можно передать отдельно, чтобы тестировать загрузку данных.
    """
    dataframe = pd.read_excel(file_path)
    dataframe = dataframe.astype(object).where(pd.notna(dataframe), None)
    return cast(list[dict[str, Any]], dataframe.to_dict(orient="records"))


def main() -> None:
    """Запускает функции курсового проекта через простое меню."""
    try:
        transactions = load_transactions()
    except (OSError, ValueError, ImportError) as error:
        print(f"Не удалось загрузить файл с операциями: {error}")
        return

    date_time = input("Введите дату и время (ГГГГ-ММ-ДД ЧЧ:ММ:СС): ").strip()
    print("Выберите раздел:")
    print("1. Главная страница")
    print("2. События")
    print("3. Простой поиск")
    print("4. Траты по категории")
    choice = input("Ваш выбор: ").strip()

    result: dict[str, Any] | list[dict[str, Any]]

    if choice == "1":
        result = home_page(transactions, date_time)
    elif choice == "2":
        period = input("Период (W, M, Y, ALL): ").strip().upper() or "M"
        result = events_page(transactions, date_time, period)
    elif choice == "3":
        query = input("Введите поисковый запрос: ")
        result = simple_search(transactions, query)
    elif choice == "4":
        category = input("Введите категорию: ").strip()
        result = spending_by_category(transactions, category, date_time[:10])
    else:
        print("Неизвестный раздел.")
        return

    print(json.dumps(result, ensure_ascii=False, indent=4, default=str))


if __name__ == "__main__":
    main()
