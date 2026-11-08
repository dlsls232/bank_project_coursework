from src.services import simple_search


def test_search_by_description(transactions):
    assert simple_search(transactions, "МАГАЗИН") == [transactions[0]]


def test_search_by_category(transactions):
    assert simple_search(transactions, "продукты") == [
        transactions[0],
        transactions[1],
        transactions[3],
    ]


def test_search_strips_spaces(transactions):
    assert simple_search(transactions, "  зарплата  ") == [transactions[2]]


def test_search_empty_query(transactions):
    assert simple_search(transactions, "   ") == []


def test_search_no_matches(transactions):
    assert simple_search(transactions, "такси") == []
