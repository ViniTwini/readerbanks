"""Тесты сервисов: кешбэк, инвесткопилка и все виды поиска."""
import json
from datetime import datetime

import pandas as pd
import pytest

from src import services


def make_df():
    return pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(
                [
                    "2021-12-01 10:00:00",
                    "2021-12-05 11:00:00",
                    "2021-12-10 12:00:00",
                    "2021-11-20 13:00:00",
                    "2021-12-15 14:00:00",
                ]
            ),
            "Сумма платежа": [-100000.0, -50000.0, -300.0, -999.0, 500.0],
            "Категория": ["Супермаркеты", "Переводы", "Фастфуд", "Супермаркеты", "Бонусы"],
            "Описание": ["Лента", "Валерий А.", "Мак", "Пятёрочка", "Кешбэк за покупки"],
        }
    )


def test_cashback_categories_count_and_values():
    answer = services.profitable_cashback_categories(make_df(), 2021, 12)
    data = json.loads(answer)
    assert len(data) >= 3
    assert data["Супермаркеты"] == 1000.0
    assert data["Переводы"] == 500.0
    assert data["Фастфуд"] == 3.0
    values = list(data.values())
    assert values == sorted(values, reverse=True)


def test_cashback_categories_other_month():
    data = json.loads(services.profitable_cashback_categories(make_df(), 2021, 11))
    assert data == {"Супермаркеты": 9.99}


def test_cashback_categories_empty():
    data = json.loads(services.profitable_cashback_categories(pd.DataFrame(
        {"Дата операции": [], "Сумма платежа": [], "Категория": []}
    ), 2021, 12))
    assert data == {}


def test_investment_bank():
    transactions = [
        {"Дата операции": "2021-12-01", "Сумма операции": -1712},
        {"Дата операции": "2021-12-10", "Сумма операции": -75},
        {"Дата операции": "2021-11-10", "Сумма операции": -1000},
        {"Дата операции": "2021-12-20", "Сумма операции": 500},
    ]
    assert services.investment_bank("2021-12", transactions, 50) == 63.0
    assert services.investment_bank("2021-12", transactions, 100) == 113.0
    assert services.investment_bank("2021-12", [], 10) == 0.0


def test_investment_bank_invalid_limit():
    with pytest.raises(ValueError):
        services.investment_bank("2021-12", [{"Дата операции": "2021-12-01", "Сумма операции": -100}], 0)


def test_simple_search_case_insensitive():
    df = make_df()
    answer = json.loads(services.simple_search("ЛЕНТА", df))
    assert len(answer) == 1
    assert answer[0]["description"] == "Лента"


def test_simple_search_by_category():
    answer = json.loads(services.simple_search("фастфуд", make_df()))
    assert len(answer) == 1


def test_simple_search_no_results():
    assert json.loads(services.simple_search("несуществующая строка", make_df())) == []


def test_search_by_phone_formats():
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(["2021-12-01", "2021-12-02", "2021-12-03"]),
            "Сумма платежа": [-100.0, -200.0, -300.0],
            "Категория": ["Мобильная связь"] * 3,
            "Описание": [
                "Я МТС +7 921 11-22-33",
                "Тинькофф Мобайл +7 995 555-55-55",
                "Пополнение счета",
            ],
        }
    )
    answer = json.loads(services.search_by_phone(df))
    assert len(answer) == 2


def test_search_by_phone_compact_format():
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(["2021-12-01"]),
            "Сумма платежа": [-100.0],
            "Категория": ["Мобильная связь"],
            "Описание": ["МТС 89000000000"],
        }
    )
    answer = json.loads(services.search_by_phone(df))
    assert len(answer) == 1


def test_search_transfers_to_individuals():
    df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(["2021-12-01", "2021-12-02", "2021-12-03"]),
            "Сумма платежа": [-100.0, -200.0, -300.0],
            "Категория": ["Переводы", "Переводы", "Другое"],
            "Описание": ["Валерий А.", "На р/с ООО ФОРТУНА", "Валерий А."],
        }
    )
    answer = json.loads(services.search_transfers_to_individuals(df))
    assert len(answer) == 1
    assert answer[0]["description"] == "Валерий А."
