from typing import Any


def simple_search(
    transactions: list[dict[str, Any]],
    search_query: str,
) -> list[dict[str, Any]]:
    """Ищет подстроку в описании или категории.

    Поиск не зависит от регистра букв.
    """
    query = search_query.strip().casefold()
    if not query:
        return []

    return [
        transaction
        for transaction in transactions
        if query in str(transaction.get("Описание", "")).casefold()
        or query in str(transaction.get("Категория", "")).casefold()
    ]
